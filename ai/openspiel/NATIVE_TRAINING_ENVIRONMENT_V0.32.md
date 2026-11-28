# Python Training Environment Requirements — v0.32

## Verified boundary

The provided OpenSpiel 2.0.2 wheel is enough for the Native C++ development build because it includes `pyspiel.so`, `spiel.h`, Abseil headers and nlohmann JSON headers. The project has verified C++20 `-O0` compilation and Tasks 31–35 focused Native smokes using the supplied wheels.

A separate existing CPython 3.13.5 environment on this host can import OpenSpiel's PyTorch Deep CFR module with `torch 2.10.0+cpu`, `numpy 2.3.5`, `scipy 1.17.0`, `absl-py 2.4.0`, `attrs 26.1.0`, `PyYAML 6.0.3`, `wrapt 2.2.1`, `ml-collections 1.1.0` and `dm-tree 0.1.10`. CUDA was not available in that CPU environment. This confirms upstream Python module import, not an actual training run.

## What must be supplied

For the pinned OpenSpiel 2.0.2 + PyTorch Deep CFR path, the direct package set used by the project lock files is:

- `open_spiel==2.0.2` (already supplied)
- `ml-collections==1.1.0` (already supplied)
- `dm-tree==0.1.10` (already supplied)
- `absl-py==2.4.0`
- `attrs==26.1.0`
- `numpy==2.3.5`
- `scipy==1.17.0`
- `PyYAML==6.0.3`
- `wrapt==2.2.1`
- `torch==2.10.0+cu128` (GPU) **or** `torch==2.10.0+cpu` (CPU)

The CUDA Torch wheel has additional NVIDIA and Triton runtime dependencies. **Do not collect these manually.** The included `tools/download_native_training_wheelhouse.sh` calls `pip download` with the package resolver and captures the entire binary transitive dependency closure. You only need to supply the resulting wheelhouse directory as a ZIP.

PyYAML and wrapt are retained in the lock set because they were absent from the minimal supplied-wheel venv and are useful to the broader Python utility/dependency environment. OpenSpiel wheel metadata directly declares `absl-py`, `attrs`, `numpy`, `scipy`, and `ml-collections`; the PyTorch Deep CFR route additionally needs `torch`, and the supplied `dm-tree` wheel is retained for OpenSpiel tree utilities.

## Download links

- [OpenSpiel 2.0.2](https://pypi.org/project/open-spiel/2.0.2/) — already supplied.
- [ml-collections 1.1.0](https://pypi.org/project/ml-collections/1.1.0/) — already supplied.
- [dm-tree 0.1.10](https://pypi.org/project/dm-tree/0.1.10/) — already supplied.
- [absl-py 2.4.0](https://pypi.org/project/absl-py/2.4.0/)
- [attrs 26.1.0](https://pypi.org/project/attrs/26.1.0/)
- [NumPy 2.3.5](https://pypi.org/project/numpy/2.3.5/)
- [SciPy 1.17.0](https://pypi.org/project/scipy/1.17.0/)
- [PyYAML 6.0.3](https://pypi.org/project/PyYAML/6.0.3/)
- [wrapt 2.2.1](https://pypi.org/project/wrapt/2.2.1/)
- [PyTorch CUDA 12.8 wheel index](https://download.pytorch.org/whl/cu128/torch/) — includes CPython 3.13 Linux x86_64 `torch-2.10.0+cu128` wheel.
- [PyTorch CPU wheel index](https://download.pytorch.org/whl/cpu/torch/) — includes CPython 3.13 Linux x86_64 CPU wheel.

## What to upload

Assuming the same target as the current project wheels — **CPython 3.13, Linux x86_64** — run this on a network-connected machine with that Python version:

```bash
cd AugmentChess_Local
bash tools/download_native_training_wheelhouse.sh cu128
```

For CPU-only use:

```bash
bash tools/download_native_training_wheelhouse.sh cpu
```

Then ZIP and upload the entire created directory:

```text
wheelhouse/native-training-cp313-linux-x86_64-cu128/
```

(or `...-cpu/`). It must contain every downloaded `.whl` and `SHA256SUMS`; do not upload only `torch.whl` or only the top-level packages. Once supplied, the project can install it without network access:

```bash
bash tools/bootstrap_native_training_env.sh cu128
```

The CUDA package is built for manylinux_2_28 x86_64, so the host should have glibc >= 2.28 and an NVIDIA driver that supports CUDA 12.8. If the target is Windows/macOS/ARM64, a different Python ABI, or older glibc, regenerate the wheelhouse for that exact platform rather than reusing these Linux wheels. The currently bundled `open_spiel` wheel is itself CPython 3.13 Linux x86_64, so a different target would also need a matching OpenSpiel wheel.

## Not required for selected PyTorch Deep CFR path

Do not add TensorFlow, Flax, Optax, Chex, pygame or pygraphviz just to make PyTorch Deep CFR import. OpenSpiel's `full` extra covers several optional visualization/solver packages and TensorFlow; that is not the project path selected here. If the eventual project training runner imports other packages, add its exact dependencies once that code exists rather than installing speculative extras.

## Important limitation

The project has not yet completed a project-specific Deep CFR training runner or an end-to-end training/evaluation run. The checks above establish that the upstream OpenSpiel PyTorch Deep CFR module and the Native game binding can be imported in a working CPU Python stack. They do not establish training readiness or that the present 266-card pool is safe to train: the card audit reports 75 enabled Passive cards without Native behavior hooks.
