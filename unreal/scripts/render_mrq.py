"""Render a baked LevelSequence to PNG frames via Movie Render Queue, in-editor.

Call like:
    UnrealEditor-Cmd.exe <project>.uproject -ExecutePythonScript="render_mrq.py connectome" \
        -unattended -nop4 -nosplash -NoSound -RenderOffScreen

The Python API handles camera-cut bindings properly (unlike the legacy
-MovieSceneCaptureType command-line path, which did not resolve the cut in
our headless setup).
"""

from __future__ import annotations

import sys
from pathlib import Path

import unreal  # type: ignore[import-not-found]

REPO = Path(__file__).resolve().parents[2]

MAP_PATH = "/Game/Maps/Venue"
SEQ_FOLDER = "/Game/Sequences"
RES = (1280, 720)
FPS = 30


def log(msg: str) -> None:
    unreal.log(f"[flynose-mrq] {msg}")


def _parse_args() -> list[str]:
    tokens, _, _ = unreal.SystemLibrary.parse_command_line(
        unreal.SystemLibrary.get_command_line()
    )
    return [t for t in tokens if not t.startswith("-") and not t.endswith(".uproject")
            and not t.endswith(".py") and t != "-ExecutePythonScript"
            and "FlyNoseSim" not in t]


def _build_job(queue: unreal.MoviePipelineQueue, seq_name: str) -> unreal.MoviePipelineExecutorJob:
    out_dir = REPO / "unreal" / "renders" / f"{seq_name}_frames"
    out_dir.mkdir(parents=True, exist_ok=True)

    job = queue.allocate_new_job(unreal.MoviePipelineExecutorJob)
    job.job_name = seq_name
    job.map = unreal.SoftObjectPath(f"{MAP_PATH}.Venue")
    job.sequence = unreal.SoftObjectPath(f"{SEQ_FOLDER}/{seq_name}.{seq_name}")

    cfg = job.get_configuration()
    out = cfg.find_or_add_setting_by_class(unreal.MoviePipelineOutputSetting)
    out.output_directory = unreal.DirectoryPath(str(out_dir))
    out.output_resolution = unreal.IntPoint(*RES)
    out.file_name_format = f"{seq_name}.{{frame_number}}"
    out.output_frame_rate = unreal.FrameRate(FPS, 1)
    out.override_existing_output = True

    cfg.find_or_add_setting_by_class(unreal.MoviePipelineDeferredPassBase)
    cfg.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_PNG)
    cfg.initialize_transient_settings()
    return job


_FINISHED = {"done": False, "errored": False}


def _on_finished(result: unreal.MoviePipelineOutputData) -> None:
    _FINISHED["done"] = True
    _FINISHED["errored"] = bool(result.get_editor_property("success") is False) if result else False
    log(f"render finished, errored={_FINISHED['errored']}")


def main() -> None:
    args = _parse_args()
    seq_names = args if args else ["connectome"]
    log(f"will render: {seq_names}")

    sub: unreal.MoviePipelineQueueSubsystem = unreal.get_editor_subsystem(
        unreal.MoviePipelineQueueSubsystem
    )
    queue = sub.get_queue()
    # Clear any previously-loaded jobs.
    for job in list(queue.get_jobs()):
        queue.delete_job(job)

    for name in seq_names:
        _build_job(queue, name)
    log(f"queued {len(queue.get_jobs())} job(s)")

    executor = unreal.MoviePipelinePIEExecutor()
    executor.on_executor_finished_delegate.add_callable_unique(_on_finished)
    sub.render_queue_with_executor_instance(executor)

    # Pump ticks until render completes. MoviePipelinePIEExecutor needs the editor
    # tick loop to progress. We block here by yielding to the system via sleep.
    import time
    deadline = time.time() + 10 * 60
    while not _FINISHED["done"] and time.time() < deadline:
        time.sleep(0.5)
    if not _FINISHED["done"]:
        raise RuntimeError("render timed out after 10 min")
    log("done")


main()
