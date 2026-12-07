# Third-party material

- **Needle 2** architecture, quantisation scheme and file format: Cactus Compute, `Cactus-Compute/needle2` and `cactus-compute/cactus` v2.0.4 (Apache-2.0). Major is trained from random initialisation; no Needle weights are used.
- **ESP32 engine** in `engine/` and `firmware/`: derived from `andrisgauracs/needle-2-esp32` (Apache-2.0).
- **Training data** (streamed, not redistributed here): FineWeb-Edu (ODC-By 1.0), Cosmopedia (Apache-2.0), TinyStories (CDLA-Sharing-1.0), Simple English Wikipedia (CC BY-SA 3.0 / GFDL), smol-smoltalk and everyday-conversations (Apache-2.0), OASST1 (Apache-2.0), Dolly 15k (CC BY-SA 3.0). Teacher-written conversations: Qwen2.5-7B-Instruct (Apache-2.0).
- **Fonts** in `web/fonts/`: Inter and JetBrains Mono (SIL Open Font License 1.1).
- Whether model weights trained on share-alike text are derivative works is debated; see `docs/NOTES.md`.

The repository itself is under the AGPL-3.0 (see `LICENSE`), and so are the published model weights.
