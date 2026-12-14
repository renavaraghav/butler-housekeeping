# Local inference for Butler

Butler runs Qwen3.5-4B for extraction and translation and Qwen3.5-0.8B for short single-issue messages. The project root's `start.ps1` launches both on loopback using llama.cpp. Inference uses the CPU and requires no cloud key.

From the Butler project directory, start the inference server in a separate PowerShell terminal.

```powershell
powershell -ExecutionPolicy Bypass -File .\local-ai\start.ps1
```

Check readiness with `Invoke-RestMethod http://127.0.0.1:8089/health`. The server returns `{"status":"ok"}` after loading. Stop it with Ctrl+C. The FastAPI backend uses model alias `butler-local` at `http://127.0.0.1:8089/v1`. A single inference slot limits memory use. Requests from concurrent staff members queue behind the active request.

The first setup on another Windows x64 machine downloads approximately 3.3 GB of model weights plus the runtime. From the Butler directory, run the following command before starting the server.

```powershell
powershell -ExecutionPolicy Bypass -File .\local-ai\setup.ps1
```

The setup script verifies SHA-256 hashes before use. The included assets are:

| Component | Pinned version | License |
| --- | --- | --- |
| [llama.cpp Windows CPU build](https://github.com/ggml-org/llama.cpp/releases/tag/b13171) | b13171 | [MIT](LICENSE.llama.cpp), additional runtime notices in the release archive |
| [Qwen3.5-4B-GGUF](https://huggingface.co/unsloth/Qwen3.5-4B-GGUF/tree/720bb031aae5488eae5d6a78768e6d826662b2ae) | Q4_K_M, revision 720bb031 | [Apache 2.0](LICENSE.Qwen) |
| [Qwen3.5-0.8B-GGUF](https://huggingface.co/unsloth/Qwen3.5-0.8B-GGUF/tree/6ab461498e2023f6e3c1baea90a8f0fe38ab64d0) | Q4_K_M, revision 6ab46149 | [Apache 2.0](LICENSE.Qwen) |

The API constrains model output with JSON Schema. The backend validates room references, allowed categories, required text and message status before saving work. A small language model can still misinterpret a valid message or mistranslate it. Staff can inspect the original text, and unclear or failed submissions go to manual review.


