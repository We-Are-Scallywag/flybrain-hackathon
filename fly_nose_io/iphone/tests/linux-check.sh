#!/bin/sh
# Run inside the official Swift container (or a Linux installation of Swift).
set -eu
tests_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
app_dir=$(dirname "$tests_dir")/FlyNose
repo_dir=$(CDPATH= cd -- "$tests_dir/../../.." && pwd)
workspace=$(mktemp -d)
trap 'rm -rf -- "$workspace"' EXIT
mkdir -p "$workspace/Sources/CircuitCheck"
cp "$app_dir/Circuit.swift" "$app_dir/Observation.swift" "$tests_dir/CircuitCheck.swift" "$tests_dir/ObservationCheck.swift" "$workspace/Sources/CircuitCheck/"
cp "$tests_dir/linux-Package.swift" "$workspace/Package.swift"
cp "$tests_dir/linux-Package.resolved" "$workspace/Package.resolved"
swift --version
for source in "$app_dir"/*.swift; do swiftc -frontend -parse "$source"; done
printf '%s\n' 'Parsed the Swift app sources.'
swiftc -O -swift-version 5 -parse-as-library "$app_dir/AdvertisingSession.swift" \
    "$tests_dir/AdvertisingSessionCheck.swift" -o "$workspace/advertiser-check"
"$workspace/advertiser-check"
cd "$workspace"
swift build --only-use-versions-from-resolved-file --jobs 4 -c release
.build/release/CircuitCheck "$repo_dir/docs/research/fly-nose-phone/fly-nose-phone.html" "$tests_dir/live_vectors.json"
