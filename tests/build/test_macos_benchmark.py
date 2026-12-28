"""The Metal benchmark's own sums (build/platforms/macos/benchmark.py, ADR 0023, D8). What it
measures needs a physical Mac; how it reads the engine and words the result does not."""

import argparse
import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def bench() -> ModuleType:
    path = ROOT / "build" / "platforms" / "macos" / "benchmark.py"
    spec = importlib.util.spec_from_file_location("aios_metal_benchmark", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses look their module up
    spec.loader.exec_module(module)
    return module


def test_memory_is_every_buffer_of_the_last_context_only(bench: ModuleType) -> None:
    trial = (
        "llama_context: constructing llama_context\n"
        "llama_kv_cache:       MTL0 KV buffer size =   900.00 MiB\n"
        "sched_reserve:       MTL0 compute buffer size =   300.00 MiB\n"
    )
    real = (
        "llama_context: constructing llama_context\n"
        "load_tensors:  MTL0_Mapped model buffer size =  5000.00 MiB\n"
        "llama_kv_cache:       MTL0 KV buffer size =   200.50 MiB\n"
        "llama_kv_cache:       MTL0 KV buffer size =   100.00 MiB\n"
        "llama_memory_recurrent:       MTL0 RS buffer size =    10.00 MiB\n"
        "sched_reserve:       MTL0 compute buffer size =    80.25 MiB\n"
        "sched_reserve:        CPU compute buffer size =     9.25 MiB\n"
    )
    assert bench.buffers(trial + real) == 400.0
    assert bench.buffers("nothing about memory") is None


def test_every_catalogue_model_with_bigger_steps_can_be_measured(bench: ModuleType) -> None:
    models = bench.catalogue()
    assert {m.tier for m in models} == {"small", "medium", "large"}
    assert all(m.url.startswith("https://") and len(m.sha256) == 64 for m in models)


def result(bench: ModuleType, *runs: list[float], memory: float | None = None) -> object:
    r = bench.Result(memory_mib=memory)
    for samples in runs:
        for key in bench.SPEEDS:
            r.add(key, samples)
    return r


def test_only_a_change_beyond_the_noise_is_shown_as_one(bench: ModuleType) -> None:
    today = result(bench, [100.0, 101.0], [100.0, 99.0])
    faster = result(bench, [150.0, 151.0], [150.0, 149.0])
    unsteady = result(bench, [90.0, 130.0], [110.0, 110.0])
    assert bench.cell(today, today, bench.READ) == "100"
    assert bench.cell(faster, today, bench.READ) == "150 (+50%)"
    assert bench.cell(unsteady, today, bench.READ) == "110 (same)"  # its own runs differ more


def test_the_report_marks_todays_setting_and_a_mac_that_got_warm(bench: ModuleType) -> None:
    args = argparse.Namespace(variant="metal", passes=2, repeat=3, quick=False)
    results = {
        bench.TODAY: result(bench, [50.0], [50.0], memory=900),
        ("f16", 512): result(bench, [50.0], [40.0], memory=1200),
    }
    out = bench.report("Mac", "b1", args, {"warnings": [], "models": {"Model": results}})
    assert "| **q8_0** | **512** | **50.0** |" in out
    assert "1,200 MiB (+300)" in out
    assert "differ by up to 20%" in out


def test_the_engine_gets_the_settings_aios_starts_it_with(bench: ModuleType) -> None:
    cmd = bench.command(Path("llama-bench"), Path("m.gguf"), ("f16", 2048))
    pairs = dict(zip(cmd[1::2], cmd[2::2], strict=True))
    assert pairs["-ctk"] == pairs["-ctv"] == "f16" and pairs["-b"] == pairs["-ub"] == "2048"
    assert pairs["-fa"] == "on" and pairs["-fitc"] == str(bench.CONTEXT) == "16384"
