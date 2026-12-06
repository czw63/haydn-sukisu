# 交接文档：为 Redmi K40 Pro+ (haydn) 编译 BakaSU + SUSFS 内核

> **给接手者的第一句话：遇到任何不确定的地方，立刻上网搜（用 `web_search` / `web_fetch`），不要凭猜测写代码。**
> 本文档已记录大量已验证事实，但 BakaSU 的 manual hook 细节可能随版本变化，以官方文档和实际源码为准。
>
> 本机可用代理：`http://127.0.0.1:7890`（本地 git / curl / gh 都走它）。GitHub Actions 是外网直连，不受影响。

---

## 一、任务目标

为 **Redmi K40 Pro+（codename `haydn`）** 的 **LineageOS 23.2 / Android 16 / 内核 5.4.302-qgki** 编译一个带 **BakaSU（原 ReSukiSU）+ SUSFS** 的内核，最终产出可直接 `fastboot flash boot_b` 的 boot.img。

**最终验收标准**：
1. GitHub Actions 编译成功，产出 `Image`
2. 该 Image 注入 `boot_base.img` 后能正常启动 Android 16
3. SukiSU 管理器显示「工作中」，SUSFS 生效

---

## 二、环境事实（已实测，勿重复验证）

### 设备
| 项 | 值 |
|---|---|
| 机型 | Redmi K40 Pro+，`M2012K11G` |
| codename | `haydn` |
| SKU | `haydnpro`（注意：有 `haydn` / `haydnpro` 两种 SKU，同一内核） |
| SoC | SM8350 / `lahaina` / 骁龙 888 |
| 同内核机型 | 红米 K40 Pro、小米 11X、小米 11i（同一设备树） |
| adb serial | `856eb818` |

### 系统
| 项 | 值 |
|---|---|
| ROM | `23.2-20261201-NIGHTLY-haydn` |
| Android | 16 / SDK 36 |
| Kernel | `5.4.302-qgki-g7ede20c8692e` |
| Build | `BP4A.251205.006` |
| 安全补丁 | Android 2026-11 / Vendor 2025-11 |

### 分区结构（关键）
```
boot_b        = kernel 37.53MB + 空 ramdisk 1.42MB   (boot header v3)
vendor_boot_b = ramdisk + cmdline（真正的启动参数在这里）
```
- A/B 设备，当前 slot **`b`**
- **没有 `init_boot` 分区**
- `/dev/block/by-name/boot_b` → `/dev/block/sde37`
- 分区大小：boot 192MB / vendor_boot 96MB

### 权限
- 设备已解锁 bootloader，`ro.boot.verifiedbootstate = orange`
- **`adb root` 可用**（LOS 是 userdebug 构建），能直接 dd 读分区
- `fastboot` 可用（platform-tools 37.0.1），但 **`fastboot fetch` 设备不支持**

---

## 三、仓库与源码

| 项 | 地址 |
|---|---|
| 构建仓库（已有 workflow） | https://github.com/czw63/haydn-sukisu |
| 内核源码 | `LineageOS/android_kernel_xiaomi_sm8350`，分支 **`lineage-23.2`** |
| 配置文件 | `arch/arm64/configs/vendor/haydn_QGKI.config` |
| BakaSU | `Baka-SU/BakaSU`（原 `ReSukiSU/ReSukiSU` 已重定向到此） |
| SUSFS | `gitlab.com/simonpunk/susfs4ksu` 或 `gitlab.com/bcrtvkcs/susfs4ksu` |

**内核源码确认**：`Makefile` 里 `VERSION=5 PATCHLEVEL=4 SUBLEVEL=302`，与设备完全一致。

**注意**：仓库里**没有 `common/` 目录**，内核根就是根目录，`drivers/` 直接可用。

---

## 四、当前手机状态（重要）

### 已经在跑 Nova 内核
| 项 | 值 |
|---|---|
| 内核 | `5.4.302-HoshinoNeko-nova-g8c4f9557` |
| 来源 | `luanmuc/haydn-kernel-nova` 的 release `haydn-8c4f9557d-official-2026-11-27` |
| SUSFS | v2.4.0（Inline Hook），`/proc/kallsyms` 有 141 个相关符号 |
| 管理器 | SukiSU-Nova v3.0.0，包名 `com.sukisu.nova`，显示「**工作中**」 |
| **限制** | **只是 `fastboot boot` 临时启动，重启会回到原厂内核** |

### 关键文件位置（本地）
路径：`D:\Program\ai\Workspace\android-device-workspace\haydn-sukisu\`

| 文件 | 大小 | 说明 |
|---|---|---|
| `boot_b_stock.img` | 192MB | 原厂 boot_b 备份，SHA256 `8C591FD27A55C0328CECFBA0A1B4FB191F20FA415BC7D663E4DA2B1BA4FCFB92` |
| `vendor_boot_b_stock.img` | 96MB | 原厂 vendor_boot_b 备份，SHA256 `6B1CBE2210706588B7C3CA064B0A60BAF368474F505992813BE4C66B7E1F0934` |
| `boot_nova_a16.img` | 192MB | **已生成并验证**：Nova kernel + 原 A16 ramdisk，`fastboot boot` 测试通过 |
| `nova/ak3/Image` | 52MB | Nova 内核原始 Image（RAW ARM64） |
| `boot_base.img` | 192MB | 同 boot_b_stock.img，用于注入基底（**未提交到 git，超过 100MB 限制**） |

### 已验证的刷写流程
```bash
# 1. 备份（已做过）
adb root
adb exec-out dd if=/dev/block/by-name/boot_b > boot_b_stock.img

# 2. 用 magiskboot 解包 + 换 kernel（在设备上执行，因为 magiskboot 是 ARM 二进制）
adb push boot_b_stock.img /data/local/tmp/
adb push new_Image /data/local/tmp/
adb shell "cd /data/local/tmp && /data/local/tmp/magiskboot unpack boot_stock.img"
adb shell "cd /data/local/tmp && cp new_Image kernel && /data/local/tmp/magiskboot repack boot.img new_boot.img"

# 3. 验证（零风险，不写分区）
fastboot -S 65536 boot new_boot.img      # -S 65536 分块，否则 192MB 会传输失败

# 4. 永久刷入
fastboot flash boot_b new_boot.img
```

**`magiskboot` 从 AnyKernel3 包里取**：`nova/ak3/tools/magiskboot`（ARM32 二进制，设备上能跑）。

---

## 五、核心技术结论（避免走弯路）

### 1. LKM 模式不可用
SukiSU 官方预构建 KMI 清单最低是 `android12-5.10`，**没有 5.4**。
5.4 属于 "GKI 1.0"，必须源码集成编译。

### 2. 正确的刷写方式
```
boot_b        = kernel + 空 ramdisk
vendor_boot_b = ramdisk + cmdline
```
**只替换 boot_b 里的 kernel，vendor_boot 完全不动。**

### 3. A14 ramdisk 不兼容 A16（已踩坑）
试过 Nova 的 `clean_boot.img`（自带 18.98MB A14 ramdisk），能启动但报 `init user0 failed`，recovery 提示格式化。
**原因**：A14 ramdisk 不认识 A16 的 FBE 加密。
**结论**：必须保留原 A16 ramdisk，只换 kernel。

### 4. `fastboot boot` 是零风险的
不写任何分区，失败强制重启即恢复。已实测。

### 5. 现成内核的问题
- gist 作者提供的 boot.img 是 **LOS 22.2** 版本，与 23.2 不匹配，不能直接用
- Nova 内核虽来自 A14 项目，但 `Image` 本身能在 5.4.302 上跑（已验证）

---

## 六、编译卡点（本次任务要解决的核心）

### 当前错误
```
KernelSU/kernel/tools/manual_hook_check.mk:83: *** You should integrate BakaSU in your kernel..  Stop.
make[1]: *** [scripts/Makefile.build:564: drivers/kernelsu] Error 2
```

### 根因
**BakaSU 的 manual hook 需要在内核源码里手动插入 hook 调用。**
`CONFIG_KSU_MANUAL_HOOK=y` 只是打开开关，**不会自动插桩**。

`manual_hook_check.mk` 会 grep 检查源码里是否存在这些符号，缺任何一 gr 编译就失败。

### 必须手改的 4 个文件

| 文件 | 需要的 hook 符号 |
|---|---|
| `fs/stat.c` | `ksu_handle_stat`、`ksu_handle_newfstat_ret`、`ksu_handle_fstat64_ret` |
| `fs/exec.c` | `ksu_handle_execveat` |
| `fs/open.c` | `ksu_handle_faccessat` |
| `kernel/reboot.c` | `ksu_handle_sys_reboot` |

### 已用 config 自动免掉的 3 个（无需改源码）

| config | 免改的文件 |
|---|---|
| `CONFIG_KSU_MANUAL_HOOK_AUTO_SETUID_HOOK=y` | `kernel/sys.c` |
| `CONFIG_KSU_MANUAL_HOOK_AUTO_INITRC_HOOK=y` | `fs/read_write.c` |
| `CONFIG_KSU_MANUAL_HOOK_AUTO_INPUT_HOOK=y` | `drivers/input/input.c` |

### 官方补丁来源
**https://bakasu.org/guide/manual-integrate.html**

该页面包含每个 hook 的**完整 diff**（含上下文行号）。已确认可访问，已部分提取过内容。
如果该页面内容与源码对不上（行号偏移），**用 `web_search` 搜最新版本，或直接看 `Baka-SU/BakaSU` 仓库里 `kernel/tools/manual_hook_check.mk` 要求的确切符号名**。

### 检查逻辑参考（manual_hook_check.mk 关键片段）
```makefile
define check_ksu_hook
  ifeq ($$(shell grep -q -F "$(1)" $(2); echo $$$$?),0)
      $$(info -- manual_hook: $(1) found)
  else
      $$(error You should integrate BakaSU in your kernel.)
  endif
endef

# 检查项：
$(eval $(call check_ksu_hook,ksu_handle_faccessat,$(srctree)/fs/open.c))
$(eval $(call check_ksu_hook,ksu_handle_stat,$(srctree)/fs/stat.c))
$(eval $(call check_ksu_hook,ksu_handle_newfstat_ret,$(srctree)/fs/stat.c))
$(eval $(call check_ksu_hook,ksu_handle_fstat64_ret,$(srctree)/fs/stat.c))
$(eval $(call check_ksu_hook,ksu_handle_sys_reboot,$(srctree)/kernel/reboot.c))   # 3.12+
# fs/exec.c 用 execveat 检查
```

**注意**：检查是 `grep -q -F`（固定字符串匹配），所以补丁里**只要出现这些符号名即可**，函数体内容由 BakaSU 自己提供。

---

## 七、已修复的 9 个构建问题（**不要回退**）

| # | 问题 | 修复方式 |
|---|---|---|
| 1 | `setup.sh` 拉取失败 | `ReSukiSU/ReSukiSU` 已重定向到 `Baka-SU/BakaSU`，用后者 |
| 2 | toolchain 路径错误 | 用 `$CLANG_DIR` 变量，不硬编码 |
| 3 | prebuilts 全量 clone 卡死 | **sparse-checkout 单版本** `clang-r416183b`（分支 `android-12.0.0_r1`） |
| 4 | **`KSU_SUSFS` 在 `choice` 块内，与 `MANUAL_HOOK` 互斥** | workflow 里用 python 把它移出 choice 块（**最深的坑**） |
| 5 | defconfig 合并丢符号 | 用 `scripts/config` 逐项设置，**不要用 `merge_config.sh`** |
| 6 | bash 语法错误 | 不要用 `\|\| { }` 跨行断言，改 for 循环 |
| 7 | 错误输出被吞 | **Build 步骤不能加 `set -e`** |
| 8 | **OOM 静默杀进程** | 必须 `make -j1`（`-j2` 会被 kill，日志无 error 行） |
| 9 | **`-Werror` 开关名错误** | 是 `CONFIG_CC_WERROR`（不是 `CONFIG_WERROR`），必须 disable |

### 第 4 个坑的详细说明
BakaSU 的 `kernel/Kconfig` 结构：
```kconfig
choice
    prompt "KernelSU Hooking Method"
    default KSU_TRACEPOINT_HOOK
config KSU_TRACEPOINT_HOOK
    ...
config KSU_MANUAL_HOOK
    ...
config KSU_SUSFS          ← 错误地放在 choice 内！
    ...
endchoice                 ← 
```
`choice` 块内选项**互斥**，导致 `MANUAL_HOOK` 和 `SUSFS` 永远不能同时为 `y`。
修复：把 `KSU_SUSFS` 块移到 `endchoice` 之后（workflow 里已有 python 脚本实现）。

### 第 9 个坑的详细说明
内核 `Makefile`：
```makefile
ifdef CONFIG_CC_WERROR
KBUILD_CFLAGS += -Werror
```
SUSFS 补丁改 `drivers/android/binder.c` 后留下未使用函数，`-Werror` 直接报错：
```
binder.c:5607: error: unused function 'binder_ioctl_freeze' [-Werror,-Wunused-function]
```

---

## 八、日志获取方法（关键！）

**`gh run view --log` 只回显脚本源码，看不到真实输出。**

正确方式：
```bash
# 1. 先拿 job id
gh run view <RUN_ID> --json jobs --jq '.jobs[].databaseId'

# 2. 用 api 取日志，必须加 --allow-escape-sequences
gh api --allow-escape-sequences \
  "repos/czw63/haydn-sukisu/actions/jobs/<JOB_ID>/logs" > log.txt
```
不加 `--allow-escape-sequences` 会返回：
`the response contains terminal escape sequences; pass --allow-escape-sequences`

**所有本地命令都要走代理**：
```powershell
$env:HTTPS_PROXY="http://127.0.0.1:7890"
```

---

## 九、GitHub Actions 环境参数

| 项 | 值 |
|---|---|
| runner | ubuntu-24.04 |
| 内存 | 15GB（另有 3GB swap） |
| CPU | 4 核 |
| 编译耗时 | `-j1` 约 15-25 分钟 |
| 并发限制 | **必须 `-j1`**，`-j2` 会 OOM |

### 触发命令
```bash
gh workflow run build.yml \
  -f ksu_ref=main \
  -f kernel_branch=lineage-23.2 \
  -f with_susfs=true
```

---

## 十、你的任务清单

1. **提取 4 个 hook 的精确 diff**
   - 从 https://bakasu.org/guide/manual-integrate.html
   - 如果行号对不上，用 `web_search` 搜，或直接看内核源码里对应函数的位置
   - 304 行号差异没关系，patch 可以模糊匹配，或直接用 `sed`/`python` 按函数名定位插入

2. **写自动插桩脚本**
   - 在 workflow 里，`Integrate BakaSU` 步骤之后、`Apply SUSFS patch` 之前（或之后都行）
   - 建议用 python 脚本：按函数签名定位，插入 `#ifdef CONFIG_KSU_MANUAL_HOOK ... #endif` 块
   - **插入后要验证**：`grep -q ksu_handle_stat fs/stat.c` 等，全部通过才继续

3. **推送到仓库跑 Actions**
   - 仓库：https://github.com/czw63/haydn-sukisu
   - 用 `git push`（已配置 proxy 和 gh credential）

4. **编译成功后注入 boot**
   - 下载产出的 `Image`
   - 用 magiskboot（在设备上）替换 `boot_base.img` 的 kernel
   - `fastboot -S 65536 boot` 先验证临时启动
   - 确认能开机后再 `fastboot flash boot_b`

---

## 十一、注意事项

### 不要做的事
- ❌ 不要 `fastboot flash boot_b` 直接用 Nova 的 `clean_boot.img`（A14 ramdisk 不兼容）
- ❌ 不要用 `merge_config.sh`（5.4 上会丢符号）
- ❌ 不要加 `set -e` 到 Build 步骤
- ❌ 不要 `make -j2` 及以上
- ❌ 不要相信 `gh run view --log` 的输出
- ❌ 不要在 vendor_boot 上做任何修改

### 出问题时
- 编译失败 → 用 `--allow-escape-sequences` 取日志，grep `error:`
- 启动失败 → `fastboot flash boot_b boot_b_stock.img` 回滚
- 完全迷路 → 手机当前有可用的 Nova 内核在跑（虽然是临时的），不要慌

### 参考文档
- BakaSU manual hook：https://bakasu.org/guide/manual-integrate.html
- KernelSU 官方文档：https://kernelsu.org/
- SUSFS 集成：https://gitlab.com/simonpunk/susfs4ksu
- haydn 编译 gist（同机型实测）：https://gist.github.com/h-isthebestletter/e58922988e4631cd63529b9ec2f1c0f4

---

## 十二、最后再说一次

**遇到任何不确定的地方，先搜再说。**

BakaSU 版本更新很快，manual hook 的符号名、文件位置都可能变化。
`manual_hook_check.mk` 里写的是**权威要求**，直接看它要什么，比猜快得多。

取最新版本的检查逻辑：
```bash
gh api "repos/Baka-SU/BakaSU/contents/kernel/tools/manual_hook_check.mk" \
  -H "Accept: application/vnd.github.raw"
```
