# Datasheets

This folder holds the manufacturer datasheets and application notes used to design and review the tree-topper star. Each PDF has a plain-text extract (`.txt`) next to it. The extracts let people and AI tools search the datasheets with ordinary text tools. The datasheet rows the design is checked against (DS- numbers, with document, page and wording) are listed in [docs/datasheet-rows.csv](../docs/datasheet-rows.csv).

## Notice

- **The PDFs and their `.txt` extracts are the property of their manufacturers and publishers.** This project claims no copyright or other intellectual-property rights in them.
- **They are not covered by this repository's licences** (MIT, CERN-OHL-P v2 and CC BY 4.0). This README itself is under CC BY 4.0.
- The three Wikipedia excerpts listed under "Formulas and reference pages" stay under Wikipedia's own licence, Creative Commons Attribution-ShareAlike (CC BY-SA), and are credited there.
- Some sources may not be shared. Those are not included here: each is credited with the address to read it at.
- They are included **for reference only**, so that readers and AI tools do not need to download them again.
- They may be out of date. **Always check the manufacturer's website for the current revision.**
- If you hold the rights to a file here and want it removed, please open an issue in this repository.

## Files

One line per document. Each `.pdf` has its `.txt` extract beside it; a name that ends in `.txt` is a page saved as text. "Not confirmed latest" means no newer revision was found but the maker's own copy could not be checked.

| File | Maker | Part | Document | Revision | URL |
|---|---|---|---|---|---|
| `AP64200SP-13.pdf`, not committed | Diodes Incorporated | AP64200SP-13, 12 V to 5 V buck (U201) | AP64200 datasheet DS43573. Its notice forbids redistribution | Rev. 2-2, December 2024 | not included, fetch from https://www.diodes.com/assets/Datasheets/AP64200.pdf |
| `AP64200SP-13_package-outline.pdf` | Diodes Incorporated | AP64200SP-13 package | Package Outline Dimensions / Suggested Pad Layout SO-8EP | 2015-06-05 | https://www.diodes.com/assets/Package-Files/SO-8EP.pdf |
| `AP64200SP-13_eval-guide.pdf`, not committed | Diodes Incorporated | AP64200SP-13 evaluation board | AP64200SP-EVM user guide. Its notice forbids redistribution | Rev. 1, January 2024 | not included, fetch from https://www.diodes.com/assets/Evaluation-Boards/AP64200SP-EVM-User-Guide.pdf |
| `74AHCT1G125GW.pdf` | Nexperia | 74AHCT1G125, LED data buffer (U701) | 74AHC1G125; 74AHCT1G125 product data sheet | Rev. 15, 2024-07-15 (distributor copy; not confirmed latest) | https://datasheet.lcsc.com/datasheet/pdf/8073bca1dc2448c37cdaaea297603515.pdf |
| `1812L075-33DR.pdf` | Littelfuse | 1812L075/33DR, input resettable fuse (F101) | PolySwitch 1812L Series datasheet | Revised 01/10/23 (not confirmed latest) | https://sy-dep-epc-lpc.web.cern.ch/components/datasheets/epc-lpc%20(converters)/1812LSeries_Polyswitch_(Littelfuse).pdf |
| `SMAJ28A.pdf` | Littelfuse | SMAJ series, covers the input TVS SMAJ24A (D102) | SMAJ Series datasheet | Revised 11/20/15 (a newer revision exists; not confirmed latest) | https://datasheet.lcsc.com/datasheet/pdf/bf298e2c0542e0172af23908598fa548.pdf |
| `SS34.pdf` | MDD (Microdiode Semiconductor) | SS34, reverse-polarity Schottky (D101) | SS32 THRU SS3200 | Rev 2024A5 (not confirmed latest) | https://datasheet.lcsc.com/datasheet/pdf/dfa1ff67dea875d0135103ba9ada713a.pdf |
| `DC-044A-2.5A-2.0.pdf` | XKB Connection | DC-044A-2.5A-2.0, 12 V through-hole barrel jack (J101) | Drawing DC-044A-2.5A-2.0 | Rev A2, 2025-12-09 (not confirmed latest) | https://datasheet.lcsc.com/datasheet/pdf/c8a7d28c591c82752486cc5620129584.pdf |
| `CL31B106KBHNNNE.pdf` | Samsung Electro-Mechanics | CL31B106KBHNNNE 10 uF 50 V and CL21A226MAQNNNE 22 uF capacitors | Standard & High Capacitors series catalogue | none printed (not confirmed latest) | https://datasheet.lcsc.com/datasheet/pdf/a1390a51092e4f3c84866ab492516a00.pdf |
| `CL31B106KBHNNNE_product-page.txt` | Samsung Electro-Mechanics | CL31B106KBHNNNE | Part data sheet page, saved as text | page version 5.0 | https://weblib.samsungsem.com/mlcc/mlcc-ec-data-sheet.do?partNumber=CL31B106KBHNNN |
| `CL31B106KBHNNNE_dc-bias.txt` | Samsung Electro-Mechanics | CL31B106KBHNNNE | DC-bias characteristic from the part page (0 to 50 V, 25 °C, 1 kHz), saved as text | read 2026-12-02 | https://weblib.samsungsem.com/mlcc/mlcc-ec-data-sheet.do?partNumber=CL31B106KBHNNN |
| `CL21A226MAQNNNE_product-page.txt` | Samsung Electro-Mechanics | CL21A226MAQNNNE | Part data sheet page, saved as text | page version 5.0 | https://weblib.samsungsem.com/mlcc/mlcc-ec-data-sheet.do?partNumber=CL21A226MAQNNN |
| `CL21A226MAQNNNE_dc-bias.txt` | Samsung Electro-Mechanics | CL21A226MAQNNNE | DC-bias characteristic from the part page (0 to 25 V, 25 °C, 120 Hz), saved as text | read 2026-12-02 | https://weblib.samsungsem.com/mlcc/mlcc-ec-data-sheet.do?partNumber=CL21A226MAQNNN |
| `CC0805KRX7R9BB104.pdf` | YAGEO | CC0805KRX7R9BB104, 100 nF 0805 | General Purpose & High Capacitance Class 2, X7R 6.3 V to 250 V | V.26, 2024-11-19 (not confirmed latest) | https://datasheet.lcsc.com/datasheet/pdf/23ccee80ee542e7cf156a772bb589942.pdf |
| `SRP1038A-100M.pdf` | Bourns | SRP1038A-100M, 10 uH buck inductor (L201) | SRP1038A Series datasheet | REV. 08/21 | https://www.bourns.com/docs/Product-Datasheets/SRP1038A.pdf |
| `SRP1038A-100M_inspection-guide.pdf` | Bourns | SRP1038A-100M | Model SRP-A Series Visual Inspection Guide | 03/15 | https://www.bourns.com/data/global/pdfs/Bourns_SRP-A_Series_Visual_Inspection_Guide.pdf |
| `HT7333-A.pdf` | Holtek | HT7333-A, 3.3 V regulator (U401) | HT73xx Series datasheet | Rev. 1.80, 2019-03-19 (not confirmed latest) | https://static.chipdip.ru/lib/704/DOC043704740.pdf |
| `STM32C011F6P6.pdf` | STMicroelectronics | STM32C011F6P6, microcontroller (U901) | STM32C011x4/x6 datasheet DS13866 | Rev 5, 2026-02-11 | https://www.st.com/resource/en/datasheet/stm32c011f6.pdf |
| `STM32C011F6P6_reference-manual.pdf` | STMicroelectronics | STM32C0x1 | Reference manual RM0490 | Rev 6, 2026-05-20 | https://www.st.com/resource/en/reference_manual/rm0490-stm32c0x1-advanced-armbased-32bit-mcus-stmicroelectronics.pdf |
| `STM32C011F6P6_errata.pdf` | STMicroelectronics | STM32C011x4/x6 | Device errata ES0569 | Rev 4, 2023-06-22 | https://www.st.com/resource/en/errata_sheet/es0569-stm32c011x4x6-device-errata-stmicroelectronics.pdf |
| `STM32C011F6P6_hardware-guide.pdf` | STMicroelectronics | STM32C0 series | AN5673 Getting started with STM32C0 MCU hardware development | Rev 3, 2024-06-28 | https://www.st.com/resource/en/application_note/an5673-getting-started-with-stm32c0-mcu-hardware-development-stmicroelectronics.pdf |
| `STM32C011F6P6_esd-note.pdf` | STMicroelectronics | STM32 MCUs and MPUs | AN5612 ESD protection of STM32 MCUs and MPUs | Rev 1, June 2022 | https://www.st.com/resource/en/application_note/an5612-esd-protection-of-stm32-mcus-and-mpus-stmicroelectronics.pdf |
| `STM32C011F6P6_bootloader-note.pdf` | STMicroelectronics | STM32 MCUs | AN2606 Introduction to system memory boot mode on STM32 MCUs | Rev 71, November 2026 | https://www.st.com/resource/en/application_note/an2606-introduction-to-system-memory-boot-mode-on-stm32-mcus-stmicroelectronics.pdf |
| `STM32C011F6P6_gpio-note.pdf` | STMicroelectronics | STM32 MCUs | AN4899 STM32 GPIO configuration for hardware settings and low-power consumption | Rev 4, May 2026 | https://www.st.com/resource/en/application_note/an4899-stm32-microcontroller-gpio-hardware-settings-and-lowpower-consumption-stmicroelectronics.pdf |
| `STM32C011F6P6_oscillator-note.pdf` | STMicroelectronics | STM8 and STM32 | AN2867 Guidelines for oscillator design | Rev 25, October 2026 | https://www.st.com/resource/en/application_note/an2867-guidelines-for-oscillator-design-on-stm8afals-and-stm32-mcusmpus-stmicroelectronics.pdf |
| `STM32C011F6P6_marking-note.pdf` | STMicroelectronics | STM32 MCUs and MPUs | TN1433 Reference device marking schematics | Rev 7, 2025-12-01 | https://www.st.com/resource/en/technical_note/tn1433-reference-device-marking-schematics-for-stm32-microcontrollers-and-microprocessors-stmicroelectronics.pdf |
| `STM32C011F6P6_jlink-listing.txt` | SEGGER | STM32C011F6 | J-Link supported-device listing and knowledge-base page, saved as text | read 2026-12-02 | https://www.segger.com/supported-devices/st/stm32c0/stm32c011f6/ and https://kb.segger.com/ST_STM32C0 |
| `SK6805MICRO-J.pdf` | OPSCO Optoelectronics | SK6805MICRO-J, addressable LED (D801 to D850) | Specification SK6805MICRO-J-000 | Rev. B/1, 2025-08-26 (not confirmed latest) | https://datasheet.lcsc.com/datasheet/pdf/bf9849aaef1781bcfc259c4203184a6b.pdf |
| `MSK12C02.pdf` | SHOU HAN | MSK12C02, power slide switch (SW601) | Specification for approval | A/0 (not confirmed latest) | https://datasheet.lcsc.com/datasheet/pdf/5162155576bfd231c35aa9a893d25c8c.pdf |
| `TS-1187A-B-A-B.pdf` | XKB Connection | TS-1187A-B-A-B, pattern button (SW602) | Drawing TS-1187A-X-X-X | A0 (not confirmed latest) | https://datasheet.lcsc.com/datasheet/pdf/56c8799ae5193945a16a1ffbe378246a.pdf |
| `20021121-00010C4LF.pdf` | Amphenol (FCI) | 20021121-00010C4LF, 2 x 5 1.27 mm SWD header (J501) | Customer drawing 20021121 | Rev N, 2017-12-19 (not confirmed latest) | https://datasheet.lcsc.com/datasheet/pdf/1ef3deeb322c08623c600676422354c1.pdf |
| `HNTC0805-104F4250FB.pdf` | R+O (Zhuhai Hongjiacheng Technology) | HNTC0805-104F4250FB, 100 kOhm NTC thermistor (TH201) | Chip NTC Thermistor Datasheet | Rev 1.0, no date (not confirmed latest) | https://datasheet.lcsc.com/datasheet/pdf/e6b85f3ecec91c8a8ba9e3676dd5f5bc.pdf |
| `PESD5V0U1UA.pdf` | Nexperia | PESD5V0U1UA, button ESD diode (D601) | Product data sheet | v.3, 2023-04-14 (not confirmed latest) | https://datasheet.lcsc.com/datasheet/pdf/2bd051ae81c3f49666732160bb445435.pdf |
| `MGFL3216F2R2MT-LF.pdf` | Shenzhen Microgate Technology | MGFL3216F2R2MT-LF, the input filter option's inductor (FB101 option, not fitted) | MGFL series Multilayer Chip Ferrite Large Current Inductor | none printed (not confirmed latest) | https://datasheet.lcsc.com/datasheet/pdf/5075b9ada8e487b04fde2f8fa06ac635.pdf?productCode=C486337 |
| `VZT101M1HTR-0607.pdf` | Lelon | VZT101M1HTR-0607, the input filter option's capacitor (C101 option, not fitted) | 2026 Capacitor Catalog, VZT/VZU series pages | Cat. 2026E1 | https://www.lelon.com.tw/upload/guides/2026%20Capacitor%20Catalog20260409094538.pdf |
| `VZT101M1HTR-0607_reflow.pdf` | Lelon | SMD aluminium capacitors | Reflow Conditions for SMD Type | Cat. 2026E1 | https://www.lelon.com.tw/upload/guides/Reflow%20Conditions%20for%20SMD%20Type20260408165403.pdf |
| `VZT101M1HTR-0607_discontinued-list.pdf` | Lelon | SMD aluminium capacitors | Anti-vibration Structure for SMD Type; Discontinued Series | Cat. 2026E1 | https://www.lelon.com.tw/upload/guides/Discontinued%20Series20260408165634.pdf |
| `VZT101M1HTR-0607_precautions.pdf` | Lelon | aluminium electrolytic capacitors | Precautions and Guidelines for Using Conductive Polymer Hybrid Capacitors and Aluminum Electrolytic Capacitors | Cat. 2026E1 | https://www.lelon.com.tw/upload/guides/2026%20Capacitor%20Catalog20260409094538.pdf |

## Emission limits

The emissions estimate ([docs/calculations/emissions.md](../docs/calculations/emissions.md)) uses published limits as a yardstick only. These two documents belong to their publishers. The ACMA list is included under the notice above; TI's article may not be shared, so it is not included: read it at the address given.

| File | Publisher | Document | Revision | URL |
|---|---|---|---|---|
| `acma_emc-standards-list_2026-12-03.pdf` | Australian Communications and Media Authority | ACMA-mandated EMC standards | cover dated February 2020 | https://www.acma.gov.au/sites/default/files/2026-07/ACMA-mandated%20EMC%20standards.pdf |
| `ti_sszt671_emi-standards-radiated_2026-12-03.pdf`, not committed | Texas Instruments | SSZT671, A Review of EMI Standards, Part 2: Radiated Emissions. Its notice forbids redistribution | July 2018 | not included, fetch from https://ti.com/lit/pdf/sszt671 |

`emission-limits_2026-12-03.txt` (in this folder) is this project's own reading of those two documents and of 47 CFR 15.107 and 15.109 (https://www.law.cornell.edu/cfr/text/47/15.107, https://www.law.cornell.edu/cfr/text/47/15.109), with every limit figure the estimate uses. It quotes those documents' figures and is kept beside them for reference.

## Formulas and reference pages

The stack-up and copper analysis ([docs/calculations/stackup.md](../docs/calculations/stackup.md)) takes its formulas and constants from these pages, all read on 2026-12-04 and saved as text. The Wikipedia excerpts are included, with their credit. The other pages and documents may not be shared, so they are not included: read them at the address given.

| File | Publisher | Document | Revision | URL |
|---|---|---|---|---|
| `wikipedia_resistivity_2026-12-04.txt` | Wikipedia contributors | "Electrical resistivity and conductivity": excerpt of the article's source text, the table of resistivity and temperature coefficient at 20 °C (silver, copper, annealed copper). Licence CC BY-SA, as Wikipedia's text; the authors are listed in the article's history | read 2026-12-04 | https://en.wikipedia.org/wiki/Electrical_resistivity_and_conductivity |
| `wikipedia_microstrip_2026-12-04.txt` | Wikipedia contributors | "Microstrip": excerpt of the article's source text, the characteristic impedance section (Wheeler and Hammerstad formulas, effective dielectric constant). Licence CC BY-SA, as Wikipedia's text; the authors are listed in the article's history | read 2026-12-04 | https://en.wikipedia.org/wiki/Microstrip |
| `wikipedia_capacitance_2026-12-04.txt` | Wikipedia contributors | "Capacitance": excerpt of the article's source text, the parallel-plate formula and the electric constant. Licence CC BY-SA, as Wikipedia's text; the authors are listed in the article's history | read 2026-12-04 | https://en.wikipedia.org/wiki/Capacitance |
| `advancedpcb_trace-width-calculator_2026-12-04.txt`, not committed | Advanced Circuits (AdvancedPCB) | PCB Trace Width Calculator: the IPC-2221 track current formula and constants. Copyright, all rights reserved | read 2026-12-04 | not included, fetch from https://www.4pcb.com/trace-width-calculator.html |
| `smps-us_trace-width-ipc2152_2026-12-04.txt`, not committed | smps.us (Lazar Rozenblat) | PCB Trace Width Calculator and Equations: the IPC-2221B Figure 6-4 equation and a curve fit to IPC-2152 Figure 5-2. Copyright | read 2026-12-04 | not included, fetch from https://www.smps.us/pcb-calculator.html |
| `smpspowersupply_ipc2221b-clearance_2026-12-04.txt`, not committed | smpspowersupply.com (Lazar Rozenblat) | IPC-2221B PCB Trace Spacing / Clearance by Voltage: columns B1, B2 and B4 of IPC-2221B Table 6-1, and the IPC-9592B spacing. Copyright | read 2026-12-04 | not included, fetch from https://www.smpspowersupply.com/ipc2221pcbclearance.html |
| `ti_scaa082a_highspeed-layout_2026-12-04.txt`, not committed | Texas Instruments | SCAA082A, High-Speed Layout Guidelines (A. Weiler, A. Pakosta, A. Verma): propagation delay, reflection coefficient, termination. TI's notice allows copies only for designs that use the TI products it describes | November 2006, revised August 2017 | not included, fetch from https://www.ti.com/lit/an/scaa082a/scaa082a.pdf |
| `ti_sdya009c_designing-with-logic_2026-12-04.txt`, not committed | Texas Instruments | SDYA009C, Designing With Logic: section 6.3, short lines as a capacitive load. Copyright, no licence granted | June 1997 | not included, fetch from https://www.ti.com/lit/an/sdya009c/sdya009c.pdf |

## Documents of parts no longer in the design

These were read while earlier parts were in the design, and are kept by the project as the record of those decisions. They are not included here, since the parts are no longer fitted; read them at the address given.

| File | Maker | Part | Document | Revision | URL |
|---|---|---|---|---|---|
| `DC-044D-2.5A-2.0-SMT.pdf`, not committed | XKB Connection | DC-044D-2.5A-2.0-SMT, surface-mount barrel jack, replaced by the through-hole DC-044A-2.5A-2.0 | Drawing X-DC-044D-2.5A-2.0-SMT | rev A1, 2025-10-13 (distributor copy) | not included, fetch from https://datasheet.lcsc.com/datasheet/pdf/e11fe254e1415ee9bd90ad9e23fac236.pdf |
| `FNR6045S100MT.pdf`, not committed | CJiang (Changjiang Microelectronics) | FNR6045S100MT, 10 uH inductor, replaced by the Bourns SRP1038A-100M | FNR Series catalogue | none printed (distributor copy) | not included, fetch from https://datasheet.lcsc.com/datasheet/pdf/a0b12ba9dfe6b9e66b6bb852b7c71c03.pdf |
| `FNTC0805X104F4250FB.pdf`, not committed | cjiang (SZ Cjiang Technology) | FNTC0805X104F4250FB, 100 kOhm NTC thermistor, an alternate never fitted | FNTC Series specification | Rev 2.0, 2026-10-16 (distributor copy) | not included, fetch from https://datasheet.lcsc.com/datasheet/pdf/16ab0e8a72788c9654698db6a882efde.pdf |
| `WS2812B-B-W.pdf`, not committed | Worldsemi | WS2812B-B/W, addressable LED, an alternative never fitted | WS2812B | Ver. V5 (distributor copy) | not included, fetch from https://datasheet.lcsc.com/datasheet/pdf/95ca05106318d8fd6b20d563f32a928f.pdf |
| `PY32F003F18P6TU.pdf`, not committed | Puya Semiconductor | PY32F003F18P6TU, microcontroller, replaced by the STM32C011F6P6 | PY32F003 Datasheet (English) | Rev 1.7, 2024-05-16 (distributor copy) | not included, fetch from https://download.kamami.pl/p1192443-PY32F003_Datasheet_Rev1.7.pdf |
| `PY32F003F18P6TU_datasheet-cn.pdf`, not committed | Puya Semiconductor | PY32F003F18P6TU | PY32F003 datasheet (Chinese) | Rev 1.9, 2022-11-29 (public mirror of the maker's documents) | not included, fetch from https://raw.githubusercontent.com/decaday/PY32_Docs/HEAD/PY32F030_003_002A/Datasheet/PY32F003/PY32F003%20datasheet%20Rev.1.9.pdf |
| `PY32F003F18P6TU_reference-manual.pdf`, not committed | Puya Semiconductor | PY32F003F18P6TU | PY32F003 Reference Manual (English) | V1.0 (public mirror of the maker's documents) | not included, fetch from https://raw.githubusercontent.com/decaday/PY32_Docs/HEAD/PY32F030_003_002A/ReferenceManual/PY32F003%20Reference%20manual%20v1.0_EN.pdf |
| `PY32F003F18P6TU_start-kit-guide.pdf`, not committed | Puya Semiconductor | PY32F003F18P6TU | PY32F003 (TSSOP20) Start Kit User Guide | Rev 1.0, 2022-07-05 (public mirror of the maker's documents) | not included, fetch from https://raw.githubusercontent.com/decaday/PY32_Docs/HEAD/PY32F030_003_002A/DevelopBoard/PY32F003(TSSOP20)-Start%20Kit%20User%20Guide%20Rev.1.0_EN.pdf |
| `PY32F003F18P6TU_faq.pdf`, not committed | Puya Semiconductor | PY32F003F18P6TU and PY32F030 | PY32F030_PY32F003 FAQ (Chinese) | V1.0, 2022-03-14 (public mirror of the maker's documents) | not included, fetch from https://raw.githubusercontent.com/decaday/PY32_Docs/main/PY32F030_003_002A/ApplicationNote/PY32F030_PY32F003%20FAQ%20V1.0.pdf |

## Board maker's pages

The board maker's capability figures in [design/fab-capabilities.csv](../design/fab-capabilities.csv) cite JLCPCB pages that were read on 2026-12-03 and saved as text. The saved copies stay out of the repository; read the pages at these addresses:

| Saved file | Page | URL |
|---|---|---|
| `jlcpcb_pcb-capabilities_2026-12-03.txt`, not committed | PCB capabilities | https://jlcpcb.com/capabilities/pcb-capabilities |
| `jlcpcb_extra-charges_2026-12-03.txt`, not committed | In what cases will there be charged extra? | https://jlcpcb.com/help/article/in-what-cases-will-there-be-charged-extra |
| `jlcpcb_copper-weight_2026-12-03.txt`, not committed | Copper weight (thickness) guide | https://jlcpcb.com/help/article/jlcpcb-copper-weight |
| `jlcpcb_board-outline_2026-12-03.txt`, not committed | PCB board outline | https://jlcpcb.com/blog/pcb-board-outline |
| `jlcpcb_slot-holes_2026-12-03.txt`, not committed | Slot holes | https://jlcpcb.com/blog/reliable-pcb-slot-holes-design |
| `jlcpcb_kicad-export-guide_2026-12-03.txt`, not committed | Gerber and drill files from KiCad 9 | https://jlcpcb.com/help/article/how-to-generate-gerber-and-drill-files-in-kicad-9 |
| `jlcpcb_quote-page-options_2026-12-03.txt`, not committed | Quote page options | https://cart.jlcpcb.com/quote |
| `jlcpcb_hasl-enig_2026-12-03.txt`, not committed | HASL and ENIG | https://jlcpcb.com/blog/how-to-resolve-short-circuit-hasl |
| `jlcpcb_osp-finish_2026-12-03.txt`, not committed | OSP finish | https://jlcpcb.com/news/jlcpcb-pcb-osp-finish |
| `jlcpcb_stackup_2-layer_2026-12-03.txt`, not committed | Standard 2-layer stack-up | https://jlcpcb.com/resources/custom-pcb |
| `jlcpcb_impedance-stackups_2026-12-03.txt`, not committed | Controlled impedance stack-ups | https://jlcpcb.com/impedance |
