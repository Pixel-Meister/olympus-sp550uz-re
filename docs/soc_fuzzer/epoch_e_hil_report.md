# Epoch E — Automated HIL Accelerator Regression Report

> **LIVE SILICON RUN — Olympus SP-550UZ (`v1.104`, `07B4:5510` `/dev/sp550uz_bridge`, parked in `PLAY`).**

- **Overall Result:** `PASS` (10/10 checks passed)
- **Health Deltas:** `crash_delta = 0` | `sio_err_delta = 0` | `media1b_timeout_delta = 0`

| # | Check ID | Category | Result | Summary |
|---:|---|---|---|---|
| 1 | `health_pre` | Safety & Health | `PASS` | svc_canary=True irq_canary=True crash=0 temp=33C bat=80% |
| 2 | `epoch_c_mem_fill` | MEM_FILL DMA | `PASS` | 65536B:13.61x, 262144B:12.74x |
| 3 | `epoch_c_media1b_yuv422` | MEDIA_1B Codec | `PASS` | bytes=4927 enc_us=3435.83 dec_ok=True mad=0.00 |
| 4 | `epoch_c_disp_isp_restore` | DISP_18 / ISP_19 Restore | `PASS` | case0=ok, case1=ok |
| 5 | `epoch_d_m2m_yuv422` | M2M 2D Scaler | `PASS` | 320x240->320x240 (17.21x, mad=0.0); 320x240->160x120 (4.43x, mad=0.0); 720x240->320x240 (10.92x, mad=0.0) |
| 6 | `epoch_d_quiescent` | Quiescent Telemetry | `PASS` | tg_off=True (tg=0x00700170) isp12_quiesced=True lcd_t0=0x002D064C lcd_t1=0x004D0297 |
| 7 | `epoch_d_mystery_isp15` | ISP_15 ADC Mirror | `PASS` | matches=32/32 mismatch=0 |
| 8 | `epoch_d_forbidden_guards` | Negative Fuzz Guards | `PASS` | 4/4 rejected |
| 9 | `epoch_d_yuv420_rootcause` | CTRL_F4 YUV420 Encode | `PASS` | hw_ok=True timed_out=False jpeg_bytes=4229 us=1770.44 |
| 10 | `health_post` | Post-Run Health Delta | `PASS` | crash_delta=0 sio_err_delta=0 media1b_timeout_delta=0 svc_canary=True irq_canary=True |
