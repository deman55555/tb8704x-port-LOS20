#!/usr/bin/env python3
"""Patch DeclanShao/android_kernel_lenovo_msm8953 (lineage-20.0) for Lenovo TB-8704X.

- Goodix GT911 touch (TB-8704X) instead of Himax (TB-8703)
- Innolux NT51021B panel as primary, reset GPIO 63, WLED backlight
- enable CONFIG_TOUCHSCREEN_GT9XX_v24, drop Himax, drop 32-bit vDSO (needs no ARM32 toolchain)
"""
import re
import pathlib
import sys

ROOT = pathlib.Path("k")
DTS = ROOT / "arch/arm64/boot/dts/qcom/tb8703"

CFG = """		goodix,cfg-group0 = [56 b0 04 80 07 0a 04 12 21 c4 52 0f 55 37 6f 74 01 01 1f aa 22 22 00 17 19 1c 14 95 34 dd 3f 42 35 11 3a 00 00 42 33 1c 15 16 16 9c 83 03 3c 3c 27 0f 0a 23 5f 90 c5 a4 23 28 5a 04 9a 26 70 8d 2f 00 86 3c 34 86 42 10 8a 58 0f 8a 70 35 98 45 4a c8 0c 09 50 12 33 88 23 43 0a 41 43 05 07 00 00 04 88 59 88 59 88 bb 25 02 0f 1e 00 00 32 1e 19 18 17 16 15 14 13 12 11 10 0f 0e 0d 0c 0b 0a 09 08 07 06 05 04 03 02 01 00 ff ff ff ff 00 01 02 03 04 05 06 07 08 09 0a 0b 0c 0d 0e 0f 10 11 12 13 14 15 16 17 18 19 1b 1c 1d 1e 1f 20 21 22 23 24 25 26 27 28 29 ff 89 01];
		goodix,cfg-group2 = [4c b0 04 80 07 0a 04 12 21 c3 52 0d 55 3c aa 54 01 01 1f aa 22 22 00 17 19 1c 14 95 34 dd 38 3a 36 11 43 00 00 43 32 1c 15 16 16 9c 82 04 3c 3c 27 0e 0a 28 50 94 c5 83 19 28 2d 04 88 2a 70 80 31 00 7d 38 34 7d 3d 10 7a 4c 0f 7a 70 2b 96 50 4a b4 08 09 50 12 22 70 23 43 0a 41 43 05 08 00 00 04 88 11 11 44 35 99 28 02 28 1e 00 00 32 1e 19 18 17 16 15 14 13 12 11 10 0f 0e 0d 0c 0b 0a 09 08 07 06 05 04 03 02 01 00 ff ff ff ff 00 01 02 03 04 05 06 07 08 09 0a 0b 0c 0d 0e 0f 10 11 12 13 14 15 16 17 18 19 1b 1c 1d 1e 1f 20 21 22 23 24 25 26 27 28 29 ff a8 01];"""

GOODIX_NODE = """        goodix_ts@5d {
		compatible = "goodix,gt9xx";
		reg = <0x5d>;
		status = "ok";
		interrupt-parent = <&tlmm>;
		interrupts = <65 0x2>;
		pinctrl-names = "pmx_ts_active","pmx_ts_suspend",
						"pmx_ts_release";
		pinctrl-0 = <&ts_int_active &ts_reset_active &ts_pwr_active>;
		pinctrl-1 = <&ts_int_suspend &ts_reset_suspend &ts_pwr_suspend>;
		pinctrl-2 = <&ts_release>;
		vcc_i2c-supply = <&pm8953_l6>;
		goodix,rst-gpio = <&tlmm 64 0x0>;
		goodix,irq-gpio = <&tlmm 65 0x2008>;
		goodix,power_ldo-gpio = <&tlmm 131 0x0>;
		goodix,i2c-pull-up;
		goodix,dbl_clk_wakeup;
%s
        };
"""


def patch_touch():
    p = DTS / "tb8703-msm8953-mtp.dtsi"
    s = p.read_text(encoding="utf-8")
    start = s.find("himax-ts@48 {")
    if start < 0:
        print("touch: already patched?")
        return
    end = s.find("\n\t};\n", start)
    if end < 0:
        end = s.find("\n        };\n", start)
    end += len("\n\t};\n")
    s = s[:start] + (GOODIX_NODE % CFG) + s[end:]
    p.write_text(s, encoding="utf-8")
    print("touch patched")


def patch_panel():
    p = DTS / "tb8703-msm8953-mdss-panels.dtsi"
    s = p.read_text(encoding="utf-8")
    s = s.replace("qcom,dsi-pref-prim-pan = <&dsi_auont51021_1200p_vid>;",
                  "qcom,dsi-pref-prim-pan = <&dsi_innont51021b_1200p_vid>;")
    if "qcom,platform-reset-gpio = <&tlmm 63 0>;" not in s:
        s = s.replace("qcom,dsi-pref-prim-pan = <&dsi_innont51021b_1200p_vid>;",
                      "qcom,dsi-pref-prim-pan = <&dsi_innont51021b_1200p_vid>;\n"
                      "        qcom,platform-reset-gpio = <&tlmm 63 0>;")
    p.write_text(s, encoding="utf-8")

    pn = DTS / "dsi-panel-innont51021b_1200p_video.dtsi"
    s = pn.read_text(encoding="utf-8")
    s = s.replace('qcom,mdss-dsi-bl-pmic-control-type = "bl_ctrl_dcs";',
                  'qcom,mdss-dsi-bl-pmic-control-type = "bl_ctrl_wled";')
    s = s.replace("qcom,mdss-dsi-bl-max-level = <255>;", "qcom,mdss-dsi-bl-max-level = <4095>;")
    s = re.sub(r"\n\s*qcom,mdss-dsi-lcden-ctrl = <&tlmm 61 0>;", "", s)
    pn.write_text(s, encoding="utf-8")
    print("panel patched")


def patch_defconfig():
    p = ROOT / "arch/arm64/configs/tb8703n_defconfig"
    lines = [l for l in p.read_text(encoding="utf-8").splitlines()
             if not l.startswith("CONFIG_TOUCHSCREEN_HIMAX_HX852XF")
             and not l.startswith("CONFIG_COMPAT_VDSO")
             and not l.startswith("CONFIG_THUMB2_COMPAT_VDSO")
             and not l.startswith("CONFIG_CC_STACKPROTECTOR")]
    lines += [
        "CONFIG_TOUCHSCREEN_GT9XX_v24=y",
        "CONFIG_TOUCHSCREEN_GT9XX_v24_UPDATE=y",
        "CONFIG_TOUCHSCREEN_GT9XX_v24_TOOL=y",
        "# CONFIG_TOUCHSCREEN_HIMAX_HX852XF is not set",
        "# CONFIG_COMPAT_VDSO is not set",
        "# CONFIG_THUMB2_COMPAT_VDSO is not set",
        "CONFIG_CC_STACKPROTECTOR_NONE=y",
    ]
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("defconfig patched")


def patch_touch_linkage():
    p = ROOT / "drivers/input/touchscreen/gt9xx_v2.4/gt9xx.c"
    s = p.read_text(encoding="utf-8", errors="ignore")
    if "extern int set_usb_charge_mode_par;" in s:
        s = s.replace("extern int set_usb_charge_mode_par;",
                      "int set_usb_charge_mode_par = 0;", 1)
        p.write_text(s, encoding="utf-8")
        print("touch linkage patched")
    else:
        print("touch linkage: nothing to do")


patch_touch()
patch_panel()
patch_defconfig()
patch_touch_linkage()
print("done")