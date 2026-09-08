#!/usr/bin/env bash
exec "${JULIA:-julia}" "$(cd "$(dirname "$0")" && pwd)/models/dga.jl" "$@"
