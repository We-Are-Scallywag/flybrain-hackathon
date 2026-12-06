#pragma once
#ifndef FLYNOSE_DOG_WINDOW_MS
#define FLYNOSE_DOG_WINDOW_MS 500
#endif
namespace flynose {
constexpr unsigned intervalMs = FLYNOSE_DOG_WINDOW_MS;
static_assert(intervalMs == 500 || intervalMs == 1000 || intervalMs == 1500, "unsupported dog interval");
}
