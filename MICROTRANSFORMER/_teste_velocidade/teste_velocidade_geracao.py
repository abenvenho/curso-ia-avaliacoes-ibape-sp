# Teste de velocidade da geração (não faz parte da aula). Rodar dentro da pasta MICROTRANSFORMER:
#   .venv/bin/python _teste_velocidade/teste_velocidade_geracao.py
import math, time, platform, torch, torch.nn as nn, torch.nn.functional as F
src = open("microtransformer_shakespeare.py", encoding="utf-8").read()
codigo = src[src.index("block_size = 64"):src.index("modelo = MicroGPT()")]
texto = open("shakespeare.txt", encoding="utf-8").read()
vocab = sorted(set(texto)); V = len(vocab)
stoi = {c: i for i, c in enumerate(vocab)}; itos = {i: c for c, i in stoi.items()}
encode = lambda s: [stoi[c] for c in s]
treino = validacao = torch.tensor(encode(texto[:5000]))
print("python", platform.python_version(), "torch", torch.__version__, platform.machine(), "mps:", torch.backends.mps.is_available())
N = 600
for dev in (["mps"] if torch.backends.mps.is_available() else []) + ["cpu"]:
    device = dev
    exec(codigo, globals())
    torch.manual_seed(0)
    m = MicroGPT().to(dev).eval()
    def A():
        idx = torch.tensor([encode("ROMEO:")], device=dev)
        for _ in range(N):
            idx = m.gerar(idx, 1, temperatura=0.8, top_k=20); c = itos[idx[0, -1].item()]
    def B():
        idx = torch.tensor([encode("ROMEO:")], device=dev)
        with torch.inference_mode():
            for _ in range(N):
                logits, _ = m(idx[:, -block_size:]); logits = logits[:, -1, :] / 0.8
                v, _ = torch.topk(logits, 20); logits[logits < v[:, [-1]]] = -float("inf")
                prox = torch.multinomial(F.softmax(logits, -1), 1)
                idx = torch.cat([idx[:, -block_size + 1:], prox], 1); c = itos[prox.item()]
    A()  # aquecimento
    for nome, f in (("A_atual", A), ("B_otimizada", B), ("A_atual", A), ("B_otimizada", B)):
        t = time.time(); f(); print(f"RESULTADO {dev} {nome}: {N/(time.time()-t):.0f} letras/s", flush=True)
