# -*- coding: utf-8 -*-
"""
dortmund_visibility.py —— ISPRS/EuroSDR Dortmund (IO) 空地可见性验证流水线

定位
----
稿① 此前 3600 场景**全部为几何仿真**，缺真实世界对照。本流水线负责补上这块：
用 Dortmund Scenario C（同一台 Sony Nex7、同一栋 Rathaus 市政厅、UAV 146 张 + 地面 204 张，
配 TLS/ALS 激光真值）验证 C2 死区闭式 **h_2 ≈ z_t** 的一个点。

验证策略（重要，别走偏）
------------------------
Scenario C 的 UAV 影像**高度不分层**（一次航次），所以它本身**扫不出** h_2 的连续变化。
因此分工是：

  ┌─ TLS 真值网格 ──► 虚拟观察点射线追踪，扫 h_2 ∈ [0, 40] m
  │                    ⇒ 得到「可见性 vs h_2」曲线 ⇒ 检查塌陷点是否落在 z_t 附近（C2）
  └─ 真实影像（UAV 146 / 地面 204）─► 只用来 **sanity check 射线追踪器本身**
        （把实拍影像中确实可见的立面区间，与射线追踪预测的区间对照）

⚠ 这个分工必须在正文写明：**几何真值来自实测激光，观察点由我们按 UGV/UAV 高度虚拟设定**。
   公开的空地数据集里没有带真实 UGV 影像的，不能让审稿人误以为有 UGV 实测。

⚠ 符号口径（取自正文，勿改写）
------------------------------
  z_t   目标高度（m）
  h_2   UAV 站位高度（m）
  C2    coincident dead zone：h_2 ≈ z_t（下视有效 iff h_2 > z_t；上视有效 iff h_2 < z_t）
        ⇒ 两者相等时两种朝向同时失效；正文标注死区半宽约 2 m
  C3    硬边界 h_u* = z_t / β，β 网格有界（正文 A5：β ∈ [0.50, 0.75)；
        z_t = 15 m 时 h_u* ∈ [20, 30] m）
  上述数值**一律从正文/证据文件读取，本脚本不写死**。

用法
----
  python dortmund_visibility.py --check-data   # 检查 external/dortmund_io/ 是否就位（当前阶段）
  python dortmund_visibility.py --plan        # 打印完整执行计划（命令序列）

数据未就位时 EXIT=3（NOT READY，非 FAIL）—— 这是预期状态，不是错误。
"""

import os
import sys

VAL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXT = os.path.join(VAL, "external", "dortmund_io")

# 期望的目录结构（对应 notes/获取指引_ISPRS_Dortmund.md 第四节）
EXPECT_DIRS = [
    ("uav", "UAV 影像（官方称 146 张）"),
    ("terr", "地面影像（官方称 204 张）"),
    ("calibration", "相机检校参数 —— 没有它无法平差，需邮件索取"),
    ("gcp", "GCP / CP 坐标（像方 + 物方）"),
    ("tls_als", "TLS 与 ALS 激光真值点云"),
]

IMAGE_EXT = (".jpg", ".jpeg", ".tif", ".tiff", ".png")


def count_images(d):
    if not os.path.isdir(d):
        return 0
    return len([f for f in os.listdir(d) if f.lower().endswith(IMAGE_EXT)])


def check_data():
    print("=" * 74)
    print("Dortmund (IO) 数据就位检查")
    print("=" * 74)
    if not os.path.isdir(EXT):
        print("  [NOT READY] %s 不存在" % EXT)
        print()
        print("  下一步：按 notes/获取指引_ISPRS_Dortmund.md 填写 ISPRS 注册表单，")
        print("          邮件收到下载说明后，把数据解压到上面这个路径。")
        print("=" * 74)
        return 3
    ok = True
    for d, desc in EXPECT_DIRS:
        p = os.path.join(EXT, d)
        n = count_images(p)
        exists = os.path.isdir(p)
        mark = "OK  " if exists else "MISS"
        if not exists:
            ok = False
        extra = ("  影像 %d 张" % n) if exists and n else ""
        print("  [%s] %-14s %s%s" % (mark, d, desc, extra))
    print("-" * 74)
    if ok:
        uav = count_images(os.path.join(EXT, "uav"))
        terr = count_images(os.path.join(EXT, "terr"))
        # 官方称 UAV 146 / TERR 204。这里只作提示，不因数量不符而判 FAIL
        # （实际发放的可能是子集，官方 Scenario A 也只发 300/1204）。
        print("  影像计数：UAV %d（官方称 146）/ 地面 %d（官方称 204）" % (uav, terr))
        if uav == 0 and terr == 0:
            print("  [NOT READY] 两个影像目录均为空")
            ok = False
    print()
    if ok:
        print("  数据已就位 ⇒ 可执行 --plan 查看后续步骤")
        print("=" * 74)
        return 0
    print("  [NOT READY] 数据不全")
    print("=" * 74)
    return 3


PLAN = """
执行计划（数据就位后按序执行）
==============================================================================
阶段 1  光束法平差，求 350 张影像的精确位姿            ★★★ 唯一技术风险点
------------------------------------------------------------------------------
  官方只给**截断到整数**的直接定位值（角 45.342° → 45，坐标取整），
  EXIF 里的 L1 GPS 受遮挡与多路径影响、误差可能较大 ⇒ 必须自己平差。

  推荐 COLMAP（有 Windows 预编译，支持导入已知内参与 GCP）：
    1) colmap feature_extractor --database_path db.sqlite --image_path <uav+terr>
    2) colmap sequential_matcher --database_path db.sqlite
    3) 导入相机检校：--ImageReader.camera_model PINHOLE --ImageReader.camera_params fx,fy,cx,cy
    4) colmap mapper --database_path db.sqlite --image_path <...> --output_path sparse
    5) 地理配准到 GCP：colmap model_aligner --input_path sparse/0
                       --ref_images_path gcp/ --ref_is_gps 0
   备选：OpenMVG（SfM_GlobalPipeline.py + SfM_Bundle_Adjustment，支持控制点约束）。

  验收：GCP 残差应显著小于仅用 EXIF 的结果；CP（检查点）独立评估，不参与平差。

阶段 2  从 TLS 点云量取目标真高 z_t
------------------------------------------------------------------------------
  在 tls_als/ 的 TLS 点云上，量取 Rathaus 市政厅立面（及其上可分辨的高目标）的真高。
  输出：z_t 的实测值 + 量取方式（哪个面、哪段区间、点数），供正文引用。

阶段 3  射线追踪扫 h_2，验证 C2 死区 h_2 ≈ z_t
------------------------------------------------------------------------------
  在 TLS 真值网格上设虚拟观察点，扫 h_2 ∈ [0, 40] m（步长待定，先 1 m 粗扫再细扫）：
    - 对每个 h_2，计算立面在 [0, z_t] 高度区间上的可见比例（下视锥 / 上视锥分别算）
    - 检查可见性的塌陷点是否落在 z_t 附近，且塌陷宽度与正文所述半宽（约 2 m）同量级
  输出：derived/dortmund_visibility_vs_h2.csv

阶段 4  用真实影像 sanity check 射线追踪器本身
------------------------------------------------------------------------------
  取 UAV 与地面影像中**确实可见**的立面区间（人工在少量影像上判读即可），
  与阶段 3 在同高度下的预测对照。这一步验的是**我们的追踪器对不对**，
  不是验 C2 —— 别把两者混为一谈。

阶段 5  落位与交付
------------------------------------------------------------------------------
  - 派生结果写 derived/（可进 DataPort）
  - 🔴 external/dortmund_io/ 严禁进包（许可 redistributable: false）
  - 正文补写：几何真值来自实测激光、观察点虚拟设定
==============================================================================
"""


def main(argv):
    if "--plan" in argv:
        print(PLAN)
        return 0
    return check_data()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
