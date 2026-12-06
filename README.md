# haydn-sukisu — Redmi K40 Pro+ (haydn) 内核级 Root

目标设备：

| 项 | 值 |
|---|---|
| 机型 | 红米 K40 Pro+ / M2012K11G / codename **haydn** / sku **haydnpro** |
| 同内核机型 | 红米 K40 Pro、小米 11X、小米 11i（同一 `haydn` 设备树） |
| SoC | SM8350 / lahaina / 骁龙 888 |
| 系统 | LineageOS **23.2**-20261201-NIGHTLY / Android 16 / SDK 36 |
| 内核 | **5.4.302-qgki-g7ede20c8692e** |
| 分区 | A/B，当前 slot **B**，**无 init_boot** |

## 为什么必须自己编译

| 方案 | 结果 |
|---|---|
| LKM 模式 | ❌ 官方预构建 KMI 最低 `android12-5.10`，无 5.4 |
| 官方 GKI 预编译内核 | ❌ 只覆盖 5.10+ |
| APatch | ⚠️ 可用但无 SUSFS，达不到隐藏需求 |
| **源码集成 + 编译** | ✅ **唯一能带 SUSFS 的路径** |

## 方案

- Root: **ReSukiSU / BakaSU**（`builtin` 分支，MANUAL_HOOK）
- 隐藏: **SUSFS**（5.4 backport）
- 编译: **GitHub Actions**（交叉工具链，只编 `Image.gz`）
- 刷入: 用 AnyKernel3 把内核塞进**你当前的 boot.img**，`fastboot flash boot_b`

## 配置文件说明

`config/haydn_QGKI.config.append` 会追加到
`arch/arm64/configs/vendor/haydn_QGKI.config`。

依据：
1. [haydn 编译 gist](https://gist.github.com/h-isthebestletter/e58922988e4631cd63529b9ec2f1c0f4) — ReSukiSU v4.1.0 + SuSFS v2.0.0 在**同款设备**实测通过
2. [SukiSU how-to-integrate](https://github.com/SukiSU-Ultra/SukiSU-Ultra/blob/main/docs/guide/how-to-integrate.md) — 4.14~5.4 走 manual hook

5.4 上三个 AUTO_HOOK 是必须的（gist 明确列出）。

## 已知风险

1. **SUSFS 补丁在 5.4 上可能失败** —— 有社区报告 `legacy_susfs` 在 QGKI 上不工作。
   workflow 已内置 `rediff`（修补 malformed patch）与 `git checkout KernelSU`（还原被误改目录）。
2. **编译可能需多轮** —— 首次失败属正常，看 `.rej` 文件定位。
3. **Keybox 与 Play Integrity** —— BASIC/DEVICE 可变绿，**STRONG 依赖 TEE，解锁后不可恢复**。

## 刷入前必须做

```powershell
adb -s 856eb818 reboot bootloader
fastboot devices
fastboot fetch boot_b D:\path\to\boot_b_stock.img
fastboot reboot
```

`boot_b_stock.img` 是唯一可靠的砖机救援，也是 AnyKernel3 的打包基底。

## Action 参数

| 参数 | 默认 | 说明 |
|---|---|---|
| `ksu_ref` | `main` | ReSukiSU/BakaSU 的 ref |
| `susfs_ref` | `master` | susfs4ksu 的 ref |
| `kernel_branch` | `lineage-23.2` | LOS 内核分支 |
| `with_susfs` | `true` | 关闭可先拿到无 SUSFS 的可用内核 |
