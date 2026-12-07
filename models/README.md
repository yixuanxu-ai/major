# Model files

Download the weights from Hugging Face into this folder:

```bash
pip install huggingface_hub
hf download theguywhosucks/major-1 major-1.cact --local-dir models
hf download theguywhosucks/major-1-think major-1-think.cact --local-dir models
```

- [Major 1](https://huggingface.co/theguywhosucks/major-1): the chip model.
- [Major 1 Think](https://huggingface.co/theguywhosucks/major-1-think): the same size, writes a short plan before every reply.

`cards/` holds the Hugging Face model pages and `chat.py`. `tools/to_gguf.py` makes the GGUF files; Ollama and llama.cpp do not support this architecture, so they cannot run them. The King models are not published.
