# Model setup

## Device requirements

- A compatible Linux device with Aidlux LMS (`sudo lms check` returns true), drivers, DSP firmware and BSP/FastRPC support.
- Python 3.10–3.12 in the Demo environment (see [Install](../README.md#1-install)).
- The SDK includes its PNPU runtime libraries. Do not install separate NPU runtime packages or override library paths.

## Targets

A single unified encrypted `.pnpu` package pair runs on every supported SoC below (QCS6490 is not supported):

| SoC ID | SoC | Target folder |
| --- | --- | --- |
| 603 | QCS8550 | `targets/pnpu/` |
| 702 | QCS8625 | `targets/pnpu/` |
| 675 | QCS8275 | `targets/pnpu/` |
| 676 | QCS9075 | `targets/pnpu/` |

| File | Role | Quantization |
| --- | --- | --- |
| `targets/pnpu/Qwen2.5-Omni-3B-Q4_K_M.pnpu` | Language backbone | Q4_K_M |
| `targets/pnpu/mmproj-Qwen2.5-Omni-3B-Q8_0.pnpu` | Vision & audio projector | Q8_0 |

## Download

From the Demo root, in the activated environment, download the encrypted PNPU model files:

```bash
hf download APLUX-Pandora/Qwen2.5-Omni-3B \
  --include "targets/pnpu/Qwen2.5-Omni-3B-Q4_K_M.pnpu" \
  --include "targets/pnpu/mmproj-Qwen2.5-Omni-3B-Q8_0.pnpu" \
  --local-dir models
```

Run `hf auth login` first if the repository is private. `hf download` verifies each large file's checksum.

## Folder layout

After the download, `models/` looks like this:

```text
models/
  targets/
    pnpu/
      Qwen2.5-Omni-3B-Q4_K_M.pnpu
      mmproj-Qwen2.5-Omni-3B-Q8_0.pnpu
```

Pass the downloaded `.pnpu` paths explicitly (`model_file` / `mmproj_file` in Python, or `--model-file` / `--mmproj-file` in `openai/start.sh`). Unencrypted or tampered model files are rejected at load time with `InputError`; live AidLux LMS authorization is checked once per model open.

## Troubleshooting

| Message or symptom | What to do |
| --- | --- |
| Model file not found | Check the `--model-file` and `--mmproj-file` paths and repeat the `hf download` command. |
| Invalid, unencrypted, or tampered model package (`InputError`) | Ensure you pass the encrypted `.pnpu` files downloaded from `APLUX-Pandora/Qwen2.5-Omni-3B` under `targets/pnpu/`. |
| LMS activation fails | Run `sudo lms check` on the device and confirm it returns true before retrying. |
