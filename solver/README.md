# Opus Magnum Sum 求解器

这个优化器固定机器布局，搜索能降低金币、通关周期与面积之和的机械臂程序。支持普通关卡和聚合物关卡。需要已有的可通关解作为起点，搜索结果不保证全局最优。

## 构建与运行

在仓库根目录执行。已在 Windows x64、Visual Studio 2022 C++ 构建工具、CMake 3.31 和 Python 3.12 环境测试。Python 部分只用标准库。

```powershell
cmake -S solver -B solver/build -A x64
cmake --build solver/build --config Release --parallel
python solver/sweep_sum.py P248
python solver/refine.py P248
python solver/blocks.py P248
python solver/start.py P248
python solver/finish.py P248
```

首次运行从排行榜下载题面与基准解，核对 verification.json 中的 SHA-256 后缓存到 solver/cache。后续可离线使用。省略关卡 ID 会遍历报告中的 16 关。其他关卡可将可信题面和起始解放到 solver/inputs 目录，文件名采用关卡内部 ID，例如 P036.puzzle 和 P036.solution，然后显式传入 P036。更换同关的起始机器前，先移走 results 中该关之前的结果。

搜索依次尝试单步删减和停机、机械臂分组调整、整段删减、开局和收尾的独立时序。各阶段共用 solver/results，保留改进后的 .solution 和操作记录。P248 的前三步实测依次得到 422、421、417 分。搜索以展开的指令保存，仓库中的成品还压缩了重复指令。

## 复验

```powershell
python solver/verify.py
```

这条命令使用报告中的指令重建 16 份停机方案并与仓库文件逐字节比较，也检查两份循环方案的分数和吞吐量。单独复验关卡可追加 ID。复验使用 [omsim](https://github.com/ianh/omsim)，对照的是报告中的历史成绩。原版游戏引擎复验结果见仓库根目录的报告，游戏及本机适配器未包含在内。

模拟器源代码、上游版本与许可声明保存在 [omsim](omsim/) 目录。程序不修改游戏存档，也不会自动投稿。
