"""Run one supervised, straight-lane physical trial from fresh Linux radio reports."""
import argparse
import asyncio
from contextlib import AsyncExitStack, asynccontextmanager
import json
import math
from pathlib import Path
import signal
import threading
import time

from fly_nose_io.competition.linux_ble.capture import capture
from fly_nose_io.competition.live_search.controller import LiveSearch
from fly_nose_io.replay import canonical, windows

SOURCE = "physical-linux"


class _AsyncSerialBoard:
    def __init__(self, robot):
        self.robot = robot

    async def identify_and_stand(self):
        return await asyncio.to_thread(self.robot.identify_and_stand)

    async def forward(self, seq, duration, *, dispatch_before):
        return await asyncio.to_thread(
            self.robot.forward, seq, duration, dispatch_before=dispatch_before
        )

    async def stop(self):
        return await asyncio.to_thread(self.robot.stop)


@asynccontextmanager
async def serial_board_session(args, stopped):
    import serial
    from fly_nose_io.competition.live_search.transport import GuardedBittle

    port = serial.Serial(port=None, baudrate=115200, timeout=.02, write_timeout=.1, exclusive=True)
    port.dtr = port.rts = False
    port.port = args.port
    # Port open and close run as one synchronous lifetime around the guarded link.
    with port:
        robot = GuardedBittle(port, supervised=lambda: not stopped.is_set(),
                              max_commands=args.max_commands, trial_s=10)
        yield _AsyncSerialBoard(robot)


serial_board_session.transport_name = "usb_serial"


async def trial(args, board_session=serial_board_session):
    from fly_nose.encoder import Advert
    from fly_nose.model import FlyNose, load_variant

    if not (args.supervised_clear_lane is True and args.receiver_travels_with_robot is True):
        raise ValueError("present operator and moving physical receiver required")
    if args.target == args.decoy:
        raise ValueError("target and decoy must differ")
    args.output.mkdir(parents=True, exist_ok=False)
    model = FlyNose(load_variant("connectome"), seed=0)
    ids = [args.target, args.decoy]
    stopped = threading.Event()
    loop = asyncio.get_running_loop()
    async with AsyncExitStack() as stack:
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, stopped.set)
            stack.callback(loop.remove_signal_handler, sig)
        journal = stack.enter_context((args.output / "trial.jsonl").open("x"))
        def log(event, **data):
            journal.write(json.dumps(dict(event=event, recorded_ns=time.monotonic_ns(), **data))+"\n")
            journal.flush()

        transport_name = getattr(board_session, "transport_name", None) or getattr(
            board_session, "__name__", type(board_session).__name__)
        log("start", source=SOURCE, receiver="travelling Spark, hci0", transport=transport_name,
            trial_tag=args.output.name, target=args.target, decoy=args.decoy,
            safety="operator-monitored clear lane and physical power switch",
            position_measurement="external operator", max_commands=args.max_commands)
        preflight = []
        try:
            with (args.output / "preflight.raw.jsonl").open("x") as out:
                await asyncio.wait_for(capture(0, ids, args.listen_ms, out, True, on_row=preflight.append),
                                       args.listen_ms / 1000 + 15)
            target_windows = list(windows(preflight, args.target, ids))
            recent = target_windows[-4:]
            viable = [row for row in recent if row["packet_count"] and model.sniff(
                [Advert(("uuid:"+args.target,), row["median_rssi_dbm"])]).kc_active.any()]
            log("preflight", target_reports=sum(r["packet_count"] for r in target_windows),
                decoy_reports=sum(r["packet_count"] for r in windows(preflight, args.decoy, ids)),
                recent_teachable_windows=len(viable))
        except Exception as exc:
            log("end", reason="preflight_error", detail=str(exc), serial_opened=False, arrival=None)
            raise
        if stopped.is_set() or not viable:
            log("end", reason="operator_stop" if stopped.is_set() else "no_recent_teachable_target",
                serial_opened=False, accepted_motion_commands=0, arrival=None)
            return

        try:
            robot = await stack.enter_async_context(board_session(args, stopped))
            stop_requested = False

            async def stop_board():
                nonlocal stop_requested
                stopped.set()
                if not stop_requested:
                    stop_requested = True
                    await robot.stop()

            stack.push_async_callback(stop_board)
            # A canceled await cannot stop a thread reading serial. Keep the board
            # open until identification has observed the stop and returned.
            identifying = asyncio.create_task(robot.identify_and_stand())
            try:
                identity = await asyncio.shield(identifying)
            except asyncio.CancelledError:
                try:
                    await stop_board()
                finally:
                    await asyncio.gather(identifying, return_exceptions=True)
                raise
        except Exception as exc:
            log("end", reason="serial_setup_error", detail=str(exc), arrival=None)
            raise
        log("board_ready", identity=identity)
        policy = LiveSearch(*ids, model, trial_tag=args.output.name, source=SOURCE,
                            forward_verified=True, receiver_with_robot=True, max_commands=args.max_commands)
        rows, arrivals = [], asyncio.Queue()
        started = None
        def receive(row):
            nonlocal started
            if started is None:
                started = time.monotonic()
            rows.append(row)
            if row["timestamp_ms"] >= (policy.last_end+500):
                arrivals.put_nowait(row["timestamp_ms"])
        raw = stack.enter_context((args.output / "live.raw.jsonl").open("x"))
        acquisition = asyncio.create_task(capture(0,ids,10000,raw,True,on_row=receive))
        movement = None
        pending_seq = pending_duration = None
        motion_replies = 0
        reason = "capture_ended"
        acquisition_deadline = time.monotonic() + 8
        try:
            while not acquisition.done():
                await asyncio.sleep(.015)
                if stopped.is_set():
                    reason="operator_stop"
                    break
                if started is None:
                    if time.monotonic() >= acquisition_deadline:
                        reason="radio_start_timeout"
                        break
                    continue
                now = round((time.monotonic()-started)*1000)
                if movement and movement.done():
                    reply=movement.result()
                    if (not isinstance(reply, dict) or type(reply.get("seq")) is not int
                            or reply["seq"] != pending_seq or type(reply.get("duration_ms")) is not int
                            or reply["duration_ms"] != pending_duration
                            or type(reply.get("terminal_k_s")) not in (int, float)
                            or not math.isfinite(reply["terminal_k_s"])):
                        raise ValueError("missing or mismatched native completion receipt")
                    motion_replies+=1
                    log("native_timed_reply", reply=reply)
                    decision=policy.acknowledge_stop(pending_seq, now)
                    movement=None
                    if decision["terminal"]:
                        reason=decision["reason"]
                        break
                if not arrivals.empty():
                    while not arrivals.empty():
                        arrivals.get_nowait()
                    next_end = policy.last_end+500
                    pair = [next((o for o in windows(rows, s, ids) if o["timestamp_ms"]==next_end),None) for s in ids]
                    if None in pair:
                        raise ValueError("missing live observation")
                    for obs in pair:
                        obs.update(obstacle=False, stop=stopped.is_set())
                    decision=policy.step(now,*pair,operator_clear=not stopped.is_set(),source=SOURCE,trial_tag=args.output.name)
                    log("decision", observation=pair, controller=decision)
                else:
                    decision=policy.poll(now,operator_clear=not stopped.is_set())
                if decision["terminal"]:
                    reason=decision["reason"]
                    break
                action=decision["action"]
                if not action:
                    continue
                if action["action"]=="stop":
                    if decision["reason"] == "lease_expired" and movement is not None:
                        # The sent command includes its native timer. No renewal is possible
                        # while waiting for its timed completion and the independent host deadline.
                        log("awaiting_native_stop", seq=pending_seq)
                        continue
                    reason=decision["reason"]
                    break
                if action["action"]!="forward" or movement is not None:
                    raise ValueError("unapproved or overlapping action")
                current_ms=(time.monotonic()-started)*1000
                cutoff = min(decision["dispatch_not_after_ms"], decision["lease_deadline_ms"])
                if stopped.is_set() or current_ms >= cutoff:
                    reason="stale_dispatch"
                    break
                pending_seq, pending_duration = action["seq"], action["duration_ms"]
                log("dispatch", action=action)
                movement=asyncio.create_task(robot.forward(pending_seq, pending_duration,
                                                          dispatch_before=started + cutoff/1000))
            if acquisition.done():
                await acquisition
        except Exception as exc:
            reason="live_acquisition_or_transport_error"
            log("fault", detail=str(exc))
            raise
        finally:
            try:
                await stop_board()
            finally:
                if movement is not None:
                    result=await asyncio.gather(movement,return_exceptions=True)
                    log("pending_transaction_at_cutoff", detail=str(result[0]))
                acquisition.cancel()
                await asyncio.gather(acquisition, return_exceptions=True)
                log("end", reason=reason, confirmed_native_completions=motion_replies, arrival=None)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--target",required=True,type=canonical)
    p.add_argument("--decoy",required=True,type=canonical)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--port",default="/dev/ttyACM0")
    p.add_argument("--listen-ms",type=int,default=5000,choices=range(2000,60001),metavar="2000..60000")
    p.add_argument("--max-commands",type=int,choices=(1,2,3),default=1)
    p.add_argument("--supervised-clear-lane",required=True,action="store_true")
    p.add_argument("--receiver-travels-with-robot",required=True,action="store_true")
    asyncio.run(trial(p.parse_args()))


if __name__=="__main__":
    main()
