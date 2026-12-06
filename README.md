# haydn-sukisu — Redmi K40 Pro+ 内核构建

当前工作流构建 **LineageOS 23.2 / Android 16 / Linux 5.4.302 的 BakaSU Manual Hook 基线**。该基线不启用 SUSFS，也不修改 Android 设备上的任何分区。

## 运行 CI

在 GitHub Actions 手动运行 **Build haydn kernel (BakaSU Manual Hook)**。默认使用以下已核对的提交：

| 输入 | 默认提交 |
|---|---|
| `kernel_branch`（接受分支、标签或提交） | LineageOS `7ede20c8692e0e0fc044754429e33cfd1d75c40d` |
| `ksu_ref` | BakaSU `8b98ae9133db451b18069e162fd888742f7d2dd3` |

自动应用 `patches/haydn-bakasu-manual.patch` 前会先检查全部补丁上下文，应用后再反向检查。变更任一 ref 时须重新核对 Hook ABI 和目标源码。构建成功后下载 `haydn-bakasu-<run_number>`，内含原始 ARM64 `Image`、实际 `config.txt`、`sources.txt` 和 `SHA256SUMS`；不生成或自动刷入 `boot.img`。

## 为什么不强行同时开启 SUSFS

[上游指南](https://bakasu.org/guide/build) 将 Manual Hook 与 SUSFS Inline 列为二选一，并注明非 GKI 内核没有现成 SUSFS 支持。此处所选 [BakaSU 提交的头文件](https://github.com/Baka-SU/BakaSU/blob/8b98ae9133db451b18069e162fd888742f7d2dd3/kernel/feature/sucompat.h#L17-L24) 中，启用 SUSFS 会把 `stat`／`faccessat` Hook 参数从用户态路径指针改成 `struct filename **`；把 `KSU_SUSFS` 移出 Kconfig `choice` 不会解决 ABI 不匹配。先独立验证 Manual Hook，不把它当作 SUSFS 构建成功。

## 首次启动前

只使用当前 LineageOS 版本匹配的原始 boot 镜像，保留原有 ramdisk。不触碰 `vendor_boot`。保留独立的原始 `boot_b` 备份并核验 SHA-256。

用 [MagiskBoot](https://topjohnwu.github.io/Magisk/tools.html) 的 `unpack -n`／`repack -n` 保留压缩 ramdisk 字节。首次启动前，在主机上检查候选是否含原样的 CI `Image` 和原厂 ramdisk：

```sh
python scripts/verify-boot-v3.py boot_base.img Image candidate.img
```

这个检查不验证 AVB，也不证明可启动。先临时启动，核对设备、slot、系统启动和管理器状态，再决定是否永久刷入。临时启动不写 boot 分区，但此期间运行的内核仍可修改设备状态，不是零风险。

旧构建和设备实验记录见 [HANDOFF.md](HANDOFF.md)。其中同时启用两种 Hook 模式的步骤已不适用于此基线。
