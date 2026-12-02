# Hardware (machine that ran the SUT and JMeter)

JMeter and the SUT ran on the same laptop, so load generator and server compete for CPU. This is a limitation to quote when reading the numbers.

| Item | Value |
|---|---|
| Machine | ASUS VivoBook X515EA |
| CPU | Intel Core i3-1115G4 @ 3.00 GHz, 2 cores / 4 logical |
| RAM | 15.7 GB |
| Disk | Toshiba KXG60ZNV512G NVMe, 477 GB |
| GPU | Intel UHD Graphics |
| OS | Windows 11 Pro 10.0.26300 |
| Node.js (SUT) | v24.20.0 |
| Java (JMeter) | OpenJDK 21.0.12 |
| JMeter | 5.6.3 (non-GUI) |

Collected with `Get-CimInstance` (Win32_Processor / ComputerSystem / DiskDrive / OperatingSystem).

dxdiag screenshots (taken 2026-12-02, computer name `BINH`): `evidence/hardware/dxdiag_system.png` and `evidence/hardware/dxdiag_display.png`. dxdiag reports 16384 MB RAM and an Intel UHD Graphics adapter (driver 31.0.101.4255).
