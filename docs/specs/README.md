# JVC source documents

The PDFs here are JVC's copyrighted documents. They are kept locally and ignored by git, so the repo can go public without rewriting history.

## In this folder

| Local file | Document | Models |
| --- | --- | --- |
| `jvc-external-command-nz900-2025.pdf` | External Command Communication Specification, Ver. 2.0, 8 Oct 2025, Doc PJ14010001B | NZ900, NZ800, RS4200, RS3200, N1188, N988, V900R, V800R |
| `jvc-external-command-nz500-2024.pdf` | External Command Communication Specification, Ver. 1.0, 6 Nov 2024, Doc PJ14020001B | NZ700, NZ500, RS2200, RS1200, N899, N888, N800, N799, N788, N700, Z7, Z5 |
| `jvc-external-command-nz9-2021.pdf` | External Command Communication Specification, Ver. 1.0, 27 Jul 2021 | NZ9, NZ8, NZ7, NP5, RS4100, RS3100, RS2100, RS1100, N11, N98, N88, N78(7), V90R, V80R, V70R, V50 |
| `jvc-external-command-nx-2018.pdf` | External Command Communication Specification, Ver. 1.2, 9 Oct 2018, Doc PJ09020002B ([JVC](https://www.us.jvc.com/projectors/pdf/2018_ILA-FPJ_Ext_Command_List_v1.2.pdf)) | RS3000, NX9, NX11, V9R; RS2000, NX7, N8, V7; RS1000, NX5, N5, N6, V5 |
| `jvc-manual-nz900-nz800.pdf` | Instructions B5A-4578-21 | NZ900, NZ800 and siblings |
| `jvc-manual-nz9-nz8-nz7-np5.pdf` | Instructions B5A-3961-41 | NZ9, NZ8, NZ7, NP5 and siblings |
| `jvc-manual-nx-3.50.pdf` | Operation manual B5A-2809-71, software 3.50 and later | NX9, NX7, NX5 and siblings |
| `jvc-lan-connection-nz500-2024.pdf` | LAN connection specification, Version 1.0, 9 Dec 2024 | NZ900, NZ800, NZ700, NZ500, RS4200, RS3200, RS2200, RS1200 |
| `jvc-lan-connection-2021.pdf` | LAN connection specification, "2021 Model", Version 1.0, 20 Jul 2021 | 2021 models |

The two 2021 files came from public copies, not from JVC's own site: [command specification](https://images.salsify.com/image/upload/s--60RpE2Ge--/nyzy8iqixxye372zbnwf.pdf), [LAN specification](https://www.snapav.com/wcsstore/ExtendedSitesCatalogAssetStore/attachments/documents/ProjectionScreens/SupportDocuments/ILAFPJ2021_LANconnection_spec_EN.pdf).

## Still missing

| Document | Why it matters |
| --- | --- |
| External Command Communication Specification, Ver. 1.5, 2 Nov 2023, Doc PJ11010004B (NZ9, NZ8, NZ7, NP5) | Source of the `[SPEC]` tags in `docs/PROTOCOL.md`, and newer than the 2021 copy here. Save it as `jvc-external-control.pdf`. |
| Key code specifications for each model | The command specifications refer to these for the remote control codes. |
| A Ver. 2.0 specification for the NZ700/500, if JVC published one | The NZ900/800 document reached Ver. 2.0 in October 2025; the copy for the NZ500 is Ver. 1.0. |
| A newer NX specification, covering firmware 3.50 | The 2018 document here predates the Frame Adapt HDR and Theater Optimizer firmware. The NX's content type, HDR level and processing, per-content picture modes, Theater Optimizer, picture modes `0B`/`16`, colour profiles `12`/`22`/`24`–`26` and the B2A model codes rest on `pyjvcprojector` (`docs/PROTOCOL.md` §7a). |
| A newer NZ9/NZ8/NZ7/NP5 specification than the 2021 copy | The NZ9 family's FILMMAKER MODE, Frame Adapt HDR 2/3, Dynamic CTRL Mode 3, Graphic mode High-res 2 and HDR level Auto(Wide) codes come from `pyjvcprojector`; the manual names the modes but not the codes. The Ver. 1.5 document above has the same codes (`docs/PROTOCOL.md` §7: picture modes `17`–`19`, Tables 4-26, 4-34, 4-35 and 4-38). It isn't on this computer and wasn't found online on 2026-12-03. |
| Any JVC specification for the Z1 and X-series | Support for these models rests on `pyjvcprojector` alone, and covers the basic commands only. |

## Which source wins

Use the newest JVC document for the model in question. For the NZ500 that's the 2024 command and LAN specifications. `docs/PROTOCOL.md` was written before most of these were found, and was checked row by row against them on 2026-12-05; its source key says what couldn't be checked.
