#!/usr/bin/env bash
set -euo pipefail

root_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ -n "${DOTNET:-}" ]]; then
  dotnet="$DOTNET"
elif command -v dotnet >/dev/null 2>&1; then
  dotnet="$(command -v dotnet)"
elif [[ -x /tmp/dotnet/dotnet ]]; then
  dotnet="/tmp/dotnet/dotnet"
else
  echo "dotnet SDK was not found" >&2
  exit 1
fi
project="$root_dir/MemoryTest.csproj"
binary="$root_dir/bin/Release/net10.0/MemoryTest.dll"
csv="$root_dir/memory_results.csv"
ssd_path="$root_dir/test_data"
flash_path="${FLASH_PATH:-/run/media/limeshot/25ED-9FE8}"

export DOTNET_CLI_HOME="${DOTNET_CLI_HOME:-/tmp/dotnet-cli-home}"
export NUGET_PACKAGES="${NUGET_PACKAGES:-/tmp/nuget-packages}"
export DOTNET_NOLOGO=1
export DOTNET_SKIP_FIRST_TIME_EXPERIENCE=1
export DOTNET_CLI_TELEMETRY_OPTOUT=1

"$dotnet" build "$project" -c Release --nologo
rm -f "$csv"
mkdir -p "$ssd_path"

for block_size in 64 32Kb 256Kb 20Mb 40Mb; do
  "$dotnet" "$binary" --memory-type RAM --block-size "$block_size" --buffer-size 64 \
    --launch-count 10 --csv "$csv"
done

for memory_type in SSD flash; do
  if [[ "$memory_type" == "SSD" ]]; then
    test_path="$ssd_path"
  else
    test_path="$flash_path"
    if [[ ! -d "$test_path" ]]; then
      echo "Flash path does not exist: $test_path" >&2
      exit 1
    fi
  fi

  for block_mib in $(seq 4 4 80); do
    "$dotnet" "$binary" --memory-type "$memory_type" --block-size "${block_mib}Mb" \
      --buffer-size 1Mb --launch-count 10 --path "$test_path" --csv "$csv"
  done

  for buffer_size in 4Kb 16Kb 64Kb 256Kb 1Mb 4Mb; do
    "$dotnet" "$binary" --memory-type "$memory_type" --block-size 64Mb \
      --buffer-size "$buffer_size" --launch-count 5 --path "$test_path" --csv "$csv"
  done
done

rmdir "$ssd_path"
echo "Results: $csv"
