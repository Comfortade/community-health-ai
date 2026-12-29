# Approved model and runtime review

Reviewed 2026-12-27 for the configured CPython 3.11.18 environment on Apple
Silicon ARM64 (M5, 16 GB unified memory). Repository revisions and sizes below
were checked against the Hugging Face repository pages on this date. No weights
were downloaded and no gated terms were accepted during this review.

## Model inventory

| Purpose | Approved repository and revision | License/access | Files and approximate size | Local runtime assessment |
|---|---|---|---|---|
| English ASR | [`openai/whisper-small`](https://huggingface.co/openai/whisper-small/tree/973afd24965f72e36ca33b3055d56a652f456b4d), revision `973afd24965f72e36ca33b3055d56a652f456b4d` | Apache-2.0 metadata; public, ungated | Safetensors weights about 967 MB, plus tokenizer/config | `mlx-whisper` runs Whisper on Apple Silicon and can load a local MLX-converted checkpoint. Keep the checkpoint in HF cache and converted artifacts in ignored `.tools/` storage. The package documentation calls for ffmpeg; `ffmpeg` is not currently on PATH. Do not install it system-wide. WAV input can be used without adding a system tool; an optional project-local ffmpeg package can be evaluated for other formats. |
| Nigerian Pidgin ASR | [`Africanvoice/african_voices_naija_small`](https://huggingface.co/Africanvoice/african_voices_naija_small/tree/8d67396f7e2ab94181eb8c63b62115b2246b8299), revision `8d67396f7e2ab94181eb8c63b62115b2246b8299` | Apache-2.0; public, ungated | Safetensors weights about 967 MB, plus tokenizer/config | Whisper Small fine-tune. Convert the exact approved checkpoint to MLX format with the same ASR runtime; do not replace it with a different Pidgin model. |
| Language understanding | [`Qwen/Qwen3.5-2B`](https://huggingface.co/Qwen/Qwen3.5-2B/tree/15852e8c16360a2fea060d615a32b45270f8a8fc), revision `15852e8c16360a2fea060d615a32b45270f8a8fc` | Apache-2.0; public, ungated | BF16 safetensors shard about 4.55 GB; full repository about 4.57 GB | `mlx-lm` supports Qwen3.5 and Apple Silicon. Use local 4-bit conversion for inference if quality and schema checks permit. Conversion needs temporary room for source and converted files and memory for loading the source; run this sequentially and unload other models. Keep context/output limits modest on 16 GB unified memory. |
| Visual evidence | [`google/medgemma-1.5-4b-it`](https://huggingface.co/google/medgemma-1.5-4b-it/tree/91850547d9f0b2fdd21aa7c5f4f3d1a8a52c243b), source revision `91850547d9f0b2fdd21aa7c5f4f3d1a8a52c243b` | User reports acknowledging Health AI Developer Foundations terms. Authenticated access to config and both source shards was verified; original BF16 weights were not downloaded. | Original source is about 8.6 GB. The approved compatible MLX Community 4-bit conversion at `762746b7a72b0b68dd8fa3f9aea5dc3980674d23` is about 3.4 GB and is cached below. | MLX-VLM adapter targets the original MedGemma model ID and is pinned to the conversion revision. The 4-bit conversion is a format/quantization of the approved model, not a model-family substitution. Image-resolution activations and generation add memory use. Native smoke verification passed; results below. |
| Embedding/retrieval | [`intfloat/multilingual-e5-small`](https://huggingface.co/intfloat/multilingual-e5-small/tree/614241f622f53c4eeff9890bdc4f31cfecc418b3), revision `614241f622f53c4eeff9890bdc4f31cfecc418b3` | MIT; public/ungated | 470.6 MB safetensors plus tokenizer/config files | Transformers/PyTorch provider uses MPS when available, CPU otherwise. Prefix queries with `query:` and reference sections with `passage:`; attention-mask mean pooling; 384 dimensions; L2 normalization; 512-token truncation. Native MPS test passed. |

Model artifact sizes are repository file sizes, not guaranteed peak memory. Actual
runtime memory also includes the OS, tokenizer, image/audio buffers, context/KV
cache and temporary conversion allocations. The Mac has 125 GiB free in the
project volume at review time. Plan sequential loading and explicit unloads;
avoid loading all four models concurrently.

## Download ledger

| Repository | Revision | Result | Verification | Cache location |
|---|---|---|---|---|
| `openai/whisper-small` | `973afd24965f72e36ca33b3055d56a652f456b4d` | Downloaded the 967 MB safetensors file plus 10 required config/tokenizer files; skipped five unrelated repository artifacts. | `hf cache verify` checked 11 cached files against the Hub. Local SHA-256 for `model.safetensors`: `1d7734884874f1a1513ed9aa760a4f8e97aaa02fd6d93a3a85d27b2ae9ca596b`. | `.tools/hf-cache/models--openai--whisper-small/snapshots/973afd24965f72e36ca33b3055d56a652f456b4d` |
| `Africanvoice/african_voices_naija_small` | `8d67396f7e2ab94181eb8c63b62115b2246b8299` | Downloaded the 967 MB safetensors file plus three config/tokenizer files; skipped two other repository files. | `hf cache verify` checked all four cached files against the Hub. Local SHA-256 for `model.safetensors`: `9839fae97b82fc15d6a34f4cae6a7b48275fa243831ac93cbba789848cb04cf7`. | `.tools/hf-cache/models--Africanvoice--african_voices_naija_small/snapshots/8d67396f7e2ab94181eb8c63b62115b2246b8299` |
| `Qwen/Qwen3.5-2B` | `15852e8c16360a2fea060d615a32b45270f8a8fc` | Downloaded the 4.55 GB safetensors shard and eight required metadata/index files. | `hf cache verify` checked 9 present files against the pinned revision; four other repository files are not cached. Local SHA-256 for the weight shard: `aa33250c4fc64891ddfaba3a314fd9542ea371843c387178b425fbcc5ed680b1`. | `.tools/hf-cache/models--Qwen--Qwen3.5-2B/snapshots/15852e8c16360a2fea060d615a32b45270f8a8fc` |
| `google/medgemma-1.5-4b-it` | `91850547d9f0b2fdd21aa7c5f4f3d1a8a52c243b` | Authenticated dry run at the exact revision accessed `config.json` and both source shards (5.0 GB and 3.6 GB). Original weights were not downloaded. | Hugging Face CLI access check succeeded after the user completed the browser device flow and acknowledged terms. | Not downloaded |
| `mlx-community/medgemma-1.5-4b-it-4bit` | `762746b7a72b0b68dd8fa3f9aea5dc3980674d23` | Downloaded one 3.4 GB safetensors file plus 13 metadata/tokenizer files. | `hf cache verify` checked all 14 files; local SHA-256 for `model.safetensors`: `e43ccfa9407e7b940b62d8b30b5e7378a7095a674f1b757cbd2746f8cb80d0cd`. | `.tools/hf-cache/models--mlx-community--medgemma-1.5-4b-it-4bit/snapshots/762746b7a72b0b68dd8fa3f9aea5dc3980674d23` |
| `intfloat/multilingual-e5-small` | `614241f622f53c4eeff9890bdc4f31cfecc418b3` | Downloaded `model.safetensors` (470,641,600 bytes), tokenizer, sentencepiece and config; six cached files checksum-verified. | `hf cache verify` checked 6 cached files; local SHA-256 for `model.safetensors`: `1a55775f53449dac10a2bcbc312469fac40b96d53198c407081a831f81c98477`. | `.tools/hf-cache/models--intfloat--multilingual-e5-small/snapshots/614241f622f53c4eeff9890bdc4f31cfecc418b3` |

The model cache is under ignored `.tools/` and is intentionally not committed.

## Runtime and safety decisions

- Keep core API dependencies separate from optional `mlx-whisper`, `mlx-lm` and
  `mlx-vlm` runtime dependencies. The observed MLX packages support Python 3.11
  and Apple Silicon. The optional extra is resolved and locked at MLX-LM 0.32.2,
  MLX-VLM 0.8.6 and MLX-Whisper 0.4.3 (MLX/MLX-Metal 0.33.0). Python 3.11
  package resolution succeeded. The managed sandbox cannot access a Metal device,
  while the host reports `Metal: Supported`; native smoke checks were therefore
  run outside the sandbox and passed for all four models.
- These current package releases bring extra dependencies, including
  Transformers and a 125 MB PyTorch wheel (on this Python 3.11 ARM64 target),
  even though the selected inference paths are MLX. They remain confined to the
  optional extra and are not imported by the core API. Do not build a separate
  Transformers inference adapter unless the selected MLX route proves
  incompatible with an approved model.
- Use the approved original repository revisions as source weights. A local MLX
  conversion/quantization is a format change of the same model, not a model
  substitution. Record the conversion command/version and output digest.
- Model loading must be lazy and serialized. The API and default tests must work
  when optional MLX packages and model weights are absent.
- Preserve the raw ASR transcript and make any correction an explicit patient
  confirmation. Qwen outputs must be parsed into a Pydantic schema and retain
  source text and offsets/references. Vision output is restricted to visible
  findings and image limitations; no diagnosis or severity inference.
- Whisper can hallucinate words, and low-resource language accuracy can be
  uneven. Do not treat transcripts as verified patient statements until the
  patient confirms them. Pidgin output should be surfaced for correction.
- MedGemma’s model card requires independent verification. The platform must
  present visual extraction as preliminary evidence and require professional
  review; it cannot produce autonomous urgency or a diagnosis. The user completed
  gated-term acceptance; only the pinned 4-bit conversion was downloaded.
- Repository revision and license status were checked before download. African
  Voices is pinned to full revision `8d67396f7e2ab94181eb8c63b62115b2246b8299`.
  A gated model is not considered approved for download merely because a
  public quantized conversion exists.

## Native inference results (2026-12-29)

Each check ran in a fresh serial process outside the sandbox on the Apple M5,
using only already cached approved checkpoints and synthetic inputs. Whisper
audio was system-synthesized and stored as 16 kHz WAV. The image input was a
synthetic abstract shape. The Whisper checkpoints were converted from their
cached revisions with the official MLX Whisper converter pinned at commit
`796f5b53cab69a3d48a44233ce21aae889e94a08`. Conversions are under ignored
`.tools/native-mlx/`; no model was downloaded during inference verification.

| Model | Result | Latency | Process peak RSS | Output and lifecycle |
|---|---:|---:|---:|---|
| `openai/whisper-small` | Pass | 2,212.2 ms | 558,940,160 bytes (533 MiB) | Transcript and timed segments; unloaded |
| `Africanvoice/african_voices_naija_small` | Pass | 1,603.1 ms | 717,438,976 bytes (684 MiB) | Transcript and timed segments; unloaded |
| `Qwen/Qwen3.5-2B` | Pass | 6,934.0 ms | 846,528,512 bytes (807 MiB) | Structured facts with exact source references; unloaded |
| `google/medgemma-1.5-4b-it` via the pinned MLX 4-bit conversion | Pass | 6,666.2 ms | 1,944,813,568 bytes (1,855 MiB) | Structured visible observations/limitations; unloaded |
| `intfloat/multilingual-e5-small` (query) | Pass | 3,250.1 ms | 949,796,864 bytes (906 MiB) | Normalized 384-dimensional vector; unloaded |
| `intfloat/multilingual-e5-small` (passage) | Pass | 78.6 ms | 953,319,424 bytes (909 MiB) | Normalized 384-dimensional vector; unloaded |

Latency is measured around the manager call, including lazy loading when it
happens within that call. Peak RSS is the process high-water mark, including the
Python runtime and all test buffers; it is not incremental model allocation.
These short synthetic checks verify load, output contracts and unload behavior,
not clinical accuracy, language quality or production throughput. In the
sandbox, importing MLX still fails with “No Metal device available”; the host
GPU is available to an unsandboxed local process. WAV is handled in-process;
MP3/FLAC/Ogg still require an external decoder such as FFmpeg, which was not
installed.

The query and passage E5 calls ran in one fresh process. Measurements include
their own provider/runtime setup and the process RSS high-water mark after each
operation. Both outputs were finite, normalized, 384-dimensional vectors.
Synthetic hybrid retrieval had previously ranked a wrist-related passage above
an unrelated ankle passage.

## Attribution

The African Voices Naija Small model card requests citation of EqualyzAI and the
African Voices Team (2025). Its model card describes the checkpoint as a
fine-tune of OpenAI Whisper Small on the African Voices Naija dataset; credit
both the fine-tuning work and its base model when describing or redistributing
use. See the [model card citation details](https://huggingface.co/Africanvoice/african_voices_naija_small#citation).

GRID3 Nigeria Health Facilities v4.0 is attributed to GRID3 under CC BY 4.0;
the source dataset is not bundled in this repository. See
[`docs/facility_data.md`](facility_data.md) for its source, version, import and
record filtering notes.

## Sources

- [Whisper Small model card and revision](https://huggingface.co/openai/whisper-small/tree/973afd24965f72e36ca33b3055d56a652f456b4d)
- [MLX Whisper package and local model API](https://pypi.org/project/mlx-whisper/)
- [African Voices Naija Small card and files](https://huggingface.co/Africanvoice/african_voices_naija_small/tree/8d67396f7e2ab94181eb8c63b62115b2246b8299)
- [Qwen3.5-2B card, revision and files](https://huggingface.co/Qwen/Qwen3.5-2B/tree/15852e8c16360a2fea060d615a32b45270f8a8fc)
- [MLX-LM package and supported model runtime](https://pypi.org/project/mlx-lm/)
- [MedGemma 1.5 original card and gated terms](https://huggingface.co/google/medgemma-1.5-4b-it)
- [MedGemma 1.5 MLX 4-bit conversion and inherited license](https://huggingface.co/mlx-community/medgemma-1.5-4b-it-4bit)
- [MLX-VLM package and Apple Silicon runtime](https://pypi.org/project/mlx-vlm/)
- [Multilingual E5-small model card, revision and license](https://huggingface.co/intfloat/multilingual-e5-small/tree/614241f622f53c4eeff9890bdc4f31cfecc418b3)
