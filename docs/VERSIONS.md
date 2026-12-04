# Versions and Sources

These are the pinned local Frontier versions recorded on 2026-12-04. The installer uses exact release identifiers and checksums. No package is silently upgraded. Hashes below are SHA-256 or SHA-512 as labelled.

| Component | Exact version | Source and verification | License / compatibility |
| --- | --- | --- | --- |
| Minecraft | 26.1.2 | Mojang version manifest; server runtime via Paper | Java 25 required by this release |
| Paper | 26.1.2 build 74 STABLE | [PaperMC downloads](https://papermc.io/downloads/paper), Fill API v3; SHA-256 `1d70b1dab9cf4a6de615209a536f3a45a2186240253c428213ce2188ab95e5f7` | Paper project terms |
| Java | Microsoft OpenJDK 25.0.1 in the local reference | Existing Prism-managed runtime; Java 25 is the compatibility requirement | Installer reuses a Java 25 runtime; does not install Java |
| Terralith | 2.6.2, `Terralith_26.1_v2.6.2.zip` | [Modrinth version f1lDwn23](https://modrinth.com/datapack/terralith/version/f1lDwn23); SHA-512 `14a7282b35cad17e0e3579b1ea33c311be576b8cb53d0e8bfecfcdaac41da25100910c0356c6c9e8a03f8928e22be7b22b5c1c6d36985cc132b1caff3d800496` | Stardust Labs custom license; installer downloads but repository does not redistribute the pack |
| Tectonic / Terratonic | 3.0.22, `tectonic_3.0.22.zip` | [Modrinth version dRHdgYqL](https://modrinth.com/datapack/tectonic/version/dRHdgYqL); SHA-512 `3fd3c1830ee3ec1742df80e49e079179b5c86b487d5ac335ac182ca43d3053cc378c36da7cad3816d1acf55eb35991d4b5eb4473a52eb1726764b97d7b4f2eb2` | MIT |
| Chunky Paper | 1.5.66 | [Modrinth version RBuKjN4k](https://modrinth.com/plugin/chunky/version/RBuKjN4k); SHA-512 `c67b14569b8624d8d4ca550f0a064703e144d388073b4c34a913c3bd34ea39351bef504542101d7f85b499b4de95c24d027a62ee64aad3f9a7051ae4bec80c52` | GPL-3.0-only; Paper/26.1.2 |
| BlueMap Paper | 5.30 | [Modrinth version kSz1wwu8](https://modrinth.com/plugin/bluemap/version/kSz1wwu8); SHA-512 `824c835e4691639fe94484919e4e7e3b1b52822a76f619b2291459173bb76cdb78057255da44589ede762c4c85e9ba6d4181c5ef24aa79941ddcc80bc4abcdd9` | MIT; release supports current Paper line |
| Distant Horizons Support | 0.14.0 | [Modrinth version R1UjEyjz](https://modrinth.com/plugin/distant-horizons-support/version/R1UjEyjz); SHA-512 `b210b81df67ee36fa048406096fbc90805af81d978d6aa53f0bda91f4120d76b1b4fe6367b980b3c2036eac233c30cf86f881cf5c574b809c8635607c9ff991a` | GPL-3.0-only; DH protocol support 3.1.x/3.2.x |
| Fabric Loader (client) | 0.20.1 stable | [Fabric](https://fabricmc.net/) | Local Prism client only; not installed on Hydra |
| Fabric API (client) | 0.155.3+26.1.2 | [Modrinth](https://modrinth.com/mod/fabric-api); SHA-512 `fa0308b42e9cd0dc3ff946f246d199d74547e0c946d7e3c9780a2537155307baf25129f69bd1349273babf879ffb4608b7e4af0740938f9c0f7b371b1c67d6ca` | Apache-2.0 |
| Sodium | 0.9.2+mc26.1.2 | [Modrinth](https://modrinth.com/mod/sodium); SHA-512 `9a3cbc8111979fb2cada74d4df24867f4a8a76053b28d76796f0d1c9156cfc96c4f7d88b07072aea8d9574d46b5bc3ebf3b4d23c09c501f0089ee37681743475` | PolyForm Shield 1.0.0 |
| Iris | 1.11.4+mc26.1.2 | [Modrinth](https://modrinth.com/mod/iris); SHA-512 `d99b309d282edb1266dfbdfeda792beba1f808334489604818d6b298c328393dcd7eb5b28a56cea14c9cf8e4eb9c088cb2e80b228b3427a836d154a368b1bcb9` | LGPL-3.0-only; requires Sodium 0.9.x |
| Distant Horizons client | 3.2.0-b-26.1.2 | [Modrinth](https://modrinth.com/mod/distanthorizons); SHA-512 `8378a68acaedba39ddcd5306f7c4ffdbb49ae47242a34031d2ec0b96ab8d4ed49614d3d5360c567b33f42212f6ac75d0d006b02ea66b85d88c8a1056d2367302` | Beta; tested local pairing joined and sent LODs, long-range quality is unverified |
| Complementary Reimagined | r5.10.1 | [Modrinth](https://modrinth.com/shader/complementary-reimagined); SHA-512 `0dd864b05e7682b7321111ffce667b7599bf61f8e99a53790a5fd6911cd16809e4b8f381b5d6b316e930e14eafafe1eb8b6e69a99c51459f931078edb224321e` | Custom license; local client only |
| Complementary Unbound | r5.10.1 | [Modrinth](https://modrinth.com/shader/complementary-unbound); SHA-512 `a4dd92aad49c96db70c12e5958febb45aea39db9d05705b9e7cab564c3e24c7b41ed39ce900a955747f2505728198b996320117429a26854781ec47264dbad02` | Custom license; local client only |
| Fabric Installer | 1.1.2 stable | [Fabric Maven](https://maven.fabricmc.net/net/fabricmc/fabric-installer/1.1.2/fabric-installer-1.1.2.jar); SHA-512 `3cbe7b69498c44d814fc95e71cd9ce9c12c45a9e1dcf01085cb3e9aaf6fe63134b701065167be1fa6e4c2df19dfa5400bc5b6b1b7fb5e99e334d24dcdca55c20` | Official Fabric installer |
| Fabric Loader (GPU lab) | 0.20.1 | Fabric metadata installer | Separate experimental generation profile only |
| Fabric API (GPU lab) | 0.155.4+26.1.2 | Modrinth; SHA-512 `db6bf7e28e8f1fb26bcd17408f82f747f61556b77a4b2635aa67fb22815523dba1bdfd1e05d8be126c154a4dc3e9988ab56adbdf06481a7d3168289981e3c60b` | Apache-2.0 |
| C2ME | 0.4.0-alpha.0.78+26.1.2 | [Modrinth](https://modrinth.com/mod/c2me-fabric); SHA-512 `425ee9377ff97e7cd580e2580021e8dd29c8a9b78e0a0e7dfc7d8d8b9cf798b763af022633a396ec4395c64af167d578abab4d0488bee9bb98db77b314972907` | Alpha; Fabric server 26.1.2 |
| C2ME OpenCL | 0.4.0-alpha.0.78+26.1.2 | [Modrinth](https://modrinth.com/mod/c2me-ocl); SHA-512 `6f466cade86d9e4dfab558a17f6f86ab95872c718587ae1e78b02288a23e2d61cd62560a321dcd1a80550e9427496d70f2fba5fbabc20f766e9d2c16607f9a13` | Alpha; matching C2ME and ScalableLux required; do not redistribute without checking its terms |
| ScalableLux | 0.2.0+fabric.2b63825 | [Modrinth](https://modrinth.com/mod/scalablelux); SHA-512 `48565a4d8a1cbd623f0044086d971f2c0cf1c40e1d0b6636a61d41512f4c1c1ddff35879d9dba24b088a670ee254e2d5842d13a30b6d76df23706fa94ea4a58b` | Fabric 26.1.2; C2ME OpenCL dependency |
| Chunky Fabric (GPU lab) | 1.5.3 | [Modrinth](https://modrinth.com/plugin/chunky); SHA-512 `b83bfe7b218d0aa6232af977ae741dc1f82b10e50cd12bb759f65cf416b8b62beccb543e587ef0b9670abe03815660f8e091bc6823624d65cf07300571573516` | Fabric 26.1.2 |
| NVIDIA OpenCL runtime (local experiment) | 580.178.04 | NVIDIA official Linux driver runfile; extracted privately under the GPU lab, not committed | Proprietary, machine-specific; do not copy this runtime blindly to Hydra |

## Acceleration evidence boundary

The local probe enumerated a GTX 1080 Ti using NVIDIA driver 580.178.04, OpenCL 3.0 / CUDA 13.0.100, and FP64. No C2ME generation run, GPU dispatch log, A/B/C benchmark, or Paper world-transfer test has completed. Benchmark result files are headers only. Treat the OpenCL backend as staged experimental software, not verified accelerated generation. See [GPU acceleration status](GPU_ACCELERATION.md).

## Datapack order and licensing

Candidate staging copies Terralith and Tectonic into each world's `datapacks/` directory. The server's enabled-pack order must be inspected after first world initialization and recorded before generation; do not infer identical terrain solely from filenames. Terralith is not committed because its Stardust Labs license restricts redistribution. Tectonic is MIT-licensed. The installer downloads both from their pinned official Modrinth releases and verifies SHA-512 before use.