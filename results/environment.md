# Environment

I produced the results in this repo in December 2026 on the laptop described below.

| | |
|---|---|
| OS | Arch Linux, kernel 7.3.7-arch1-1, x86_64 |
| GPU | NVIDIA GeForce RTX 4070 Laptop GPU, compute capability 8.9 (sm_89) |
| Driver | 620.85.02, CUDA 13.5 driver API |
| System toolkit | Arch package cuda in /opt/cuda: nvcc and ptxas V13.5.79, nvdisasm V13.5.76 |
| nvdisasm for 12.x cubins | V12.9.88, from NVIDIA's redist archive `cuda_nvdisasm-linux-x86_64-12.9.88-archive.tar.xz` (the 13.x one cannot read sm_72 and older) |
| Python | 3.14.10 (the scripts use only the standard library and libcuda.so.1) |
| clang | 24.0.0git, a local build of upstream LLVM (used only in `frontends.md`; the binary does not record its commit) |

No other GPU was used. Results for other architectures come from reading SASS and are marked as such.

## Other ptxas versions

Taken from NVIDIA's PyPI wheels (`nvidia-cuda-nvcc-cu12` for 12.x, `nvidia-cuda-nvcc` for
13.x): the newest patch release of each minor version, plus 12.2.91. Each wheel was checked against the sha256 PyPI publishes and unpacked into
its own folder under `~/ptxas-versions/`. There is no 12.7 release.

| ptxas | wheel | wheel sha256 |
|---|---|---|
| V12.0.140 | `nvidia_cuda_nvcc_cu12-12.0.140-py3-none-manylinux1_x86_64.whl` | `958d54df87d0c0b7207e7fed403d6eeda0890a01cc44cfeaccf87c7f90e9b165` |
| V12.1.105 | `nvidia_cuda_nvcc_cu12-12.1.105-py3-none-manylinux1_x86_64.whl` | `a0712a05ffd57d9f017580ffcc808b207f7f4ef7a5ca8ac1312318b153739a18` |
| V12.2.91 | `nvidia_cuda_nvcc_cu12-12.2.91-py3-none-manylinux1_x86_64.whl` | `a91ec7b095298fcc20b6da592930351cd826fe3d634ce47a6f2badd18e7e6934` |
| V12.2.140 | `nvidia_cuda_nvcc_cu12-12.2.140-py3-none-manylinux1_x86_64.whl` | `c6ff4ae7a636eb6cab7621191e19ac3779690686bbcf52c04d8b1ca2944e1e27` |
| V12.3.107 | `nvidia_cuda_nvcc_cu12-12.3.107-py3-none-manylinux1_x86_64.whl` | `a3344b94f5e89023fa17e0bbf8fb0dd26d5ef6f4091a5aab08f215e4999eac62` |
| V12.4.131 | `nvidia_cuda_nvcc_cu12-12.4.131-py3-none-manylinux2014_x86_64.whl` | `e4c9a35435c3b0e36c6397c5696334c9ea6650e524736cbd1c5d345ea099bb04` |
| V12.5.82 | `nvidia_cuda_nvcc_cu12-12.5.82-py3-none-manylinux2014_x86_64.whl` | `b03e545b8e8c3ce7ebcd7fc44063180ff52ff01d064ece2127ed90a04ef12cd0` |
| V12.6.85 | `nvidia_cuda_nvcc_cu12-12.6.85-py3-none-manylinux1_x86_64.manylinux_2_5_x86_64.whl` | `d75d9d74599f4d7c0865df19ed21b739e6cb77a6497a3f73d6f61e8038a765e4` |
| V12.8.93 | `nvidia_cuda_nvcc_cu12-12.8.93-py3-none-manylinux2010_x86_64.manylinux_2_12_x86_64.whl` | `2d6dc36fb7cb5ac9c0b8825bc13d193c35487a315664007287d0126531238011` |
| V12.9.86 | `nvidia_cuda_nvcc_cu12-12.9.86-py3-none-manylinux2010_x86_64.manylinux_2_12_x86_64.whl` | `5d6a0d32fdc7ea39917c20065614ae93add6f577d840233237ff08e9a38f58f0` |
| V13.0.88 | `nvidia_cuda_nvcc-13.0.88-py3-none-manylinux2014_x86_64.manylinux_2_17_x86_64.whl` | `56fe502eb77625a12f25172caa3cdddb4e4c8ba2c8c17dba44b164761b380f03` |
| V13.1.115 | `nvidia_cuda_nvcc-13.1.115-py3-none-manylinux2014_x86_64.manylinux_2_17_x86_64.whl` | `fe5c0604869dfbc837bdce9e1eef8e4f0e0d103c29e3875014ba3538c70efb74` |
| V13.2.86 | `nvidia_cuda_nvcc-13.2.86-py3-none-manylinux2014_x86_64.manylinux_2_17_x86_64.whl` | `7d3f56c8d705bad35bbba69eb0470d90856fd5d4dc48c6a6173aaf1e9f887cf5` |
| V13.3.73 | `nvidia_cuda_nvcc-13.3.73-py3-none-manylinux2014_x86_64.manylinux_2_17_x86_64.whl` | `f483af83166c4fa356a21606076d553b0b4ceaebbd9912e537545080db695bdd` |
| V13.4.92 | `nvidia_cuda_nvcc-13.4.92-py3-none-manylinux2014_x86_64.manylinux_2_17_x86_64.whl` | `a1f3bfb27299e060b444d5df1f4bcd762501326cf0fd3141ed61756816ab9a0e` |
| V13.5.79 | `nvidia_cuda_nvcc-13.5.79-py3-none-manylinux2010_x86_64.manylinux_2_12_x86_64.whl` | `076e24caf034a5d4ccb55246047f60aa2ed66cd3af374b82b3fc5a6247ddf3ad` |
