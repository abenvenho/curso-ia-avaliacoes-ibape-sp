# %% [markdown]
# # Microtransformer: um GPT minúsculo que aprende a escrever como Shakespeare
# Curso **Inteligência Artificial Aplicada à Engenharia de Avaliações** (IBAPE/SP)
#
# Baseado no projeto **nanoGPT** de Andrej Karpathy (https://github.com/karpathy/nanoGPT, licença MIT)
# e na aula "Let's build GPT: from scratch, in code, spelled out". O código foi reduzido e comentado em português.
#
# Roteiro:
# 1. Texto de treino e **tokenização** (caractere a caractere)
# 2. **Embedding** + **codificação posicional**
# 3. Blocos de **atenção multicabeças** + MLP
# 4. **Treinamento** (gradiente descendente, função de perda)
# 5. **Geração**: o modelo prevê o próximo token e sorteia segundo as probabilidades
#
# **Esta versão treina com o *Tiny Shakespeare***, o mesmo texto do exemplo do Karpathy: cerca de 40 mil linhas das peças de Shakespeare, 1,1 milhão de caracteres (230 vezes o corpus de avaliações). O modelo e o código são exatamente os mesmos da versão com avaliações: só o texto muda.
#
# Requisitos: `pip install torch matplotlib` (o treino leva cerca de 2,5 minutos em CPU).

# %%
import copy, math, os, sys, time, urllib.request
import torch
import torch.nn as nn
import torch.nn.functional as F

torch.manual_seed(1337)
device = "cuda" if torch.cuda.is_available() else ("mps" if torch.backends.mps.is_available() else "cpu")
print("dispositivo:", device)

# %% [markdown]
# ## 1. Texto de treino
# Usamos o *Tiny Shakespeare* (arquivo `shakespeare.txt`, 1,1 milhão de caracteres), o texto do exemplo clássico do Karpathy.
# Se o arquivo não estiver na pasta, o programa baixa da internet e guarda uma cópia.
# Compare com a versão de avaliações: lá eram 5 mil caracteres; aqui são 1,1 milhão. O resto do programa é idêntico.

# %%
ARQUIVO = "shakespeare.txt"   # Tiny Shakespeare: falas das peças, 1,1 milhão de caracteres
URL = "https://raw.githubusercontent.com/karpathy/char-rnn/master/data/tinyshakespeare/input.txt"

if not os.path.exists(ARQUIVO):            # primeira vez: baixa da internet e guarda uma cópia
    urllib.request.urlretrieve(URL, ARQUIVO)
with open(ARQUIVO, encoding="utf-8") as f:
    texto = f.read()
print(f"{len(texto):,} caracteres")
print(texto[:300])

# %% [markdown]
# ## 2. Tokenização
# Aqui cada **caractere** é um token (o nanoGPT original também tem esta versão, "shakespeare_char").
# Os modelos comerciais usam tokenizadores por subpalavras (BPE), com 100 a 200 mil tokens no vocabulário.

# %%
vocab = sorted(set(texto))
V = len(vocab)
stoi = {c: i for i, c in enumerate(vocab)}
itos = {i: c for c, i in stoi.items()}
encode = lambda s: [stoi[c] for c in s]
decode = lambda l: "".join(itos[i] for i in l)
print("tamanho do vocabulário:", V)
print("vocabulário:", "".join(vocab))
print("'Romeo' ->", encode("Romeo"))

dados = torch.tensor(encode(texto), dtype=torch.long)
n = int(0.9 * len(dados))
treino, validacao = dados[:n], dados[n:]   # 10% fora da amostra para medir sobreajuste

# %% [markdown]
# ## 3. Hiperparâmetros
# Um GPT de verdade tem dezenas de camadas, milhares de dimensões e bilhões de pesos.
# O nosso tem cerca de 0,8 milhão de pesos para treinar em minutos num notebook.

# %%
block_size = 64     # contexto: quantos tokens o modelo enxerga de uma vez
batch_size = 32     # quantas sequências por passo de treino
n_embd     = 128    # dimensão do vetor de embedding
n_head     = 4      # cabeças de atenção
n_layer    = 4      # blocos transformer empilhados
dropout    = 0.1
max_iters  = 1500
eval_every = 100
lr         = 1e-3

def lote(split):
    d = treino if split == "treino" else validacao
    ix = torch.randint(len(d) - block_size - 1, (batch_size,))
    x = torch.stack([d[i:i + block_size] for i in ix])
    y = torch.stack([d[i + 1:i + block_size + 1] for i in ix])   # alvo = próximo token
    return x.to(device), y.to(device)

# %% [markdown]
# ## 4. O modelo
# **Atenção**: cada token gera três vetores, *Query* (o que procuro), *Key* (o que ofereço) e *Value* (o que transmito).
#
# $\text{Atenção}(Q,K,V)=\text{softmax}\left(\dfrac{QK^\top}{\sqrt{d_k}}\right)V$
#
# A máscara causal impede que um token "veja" os tokens futuros.

# %%
class CabecaAtencao(nn.Module):
    def __init__(self, d_head):
        super().__init__()
        self.q = nn.Linear(n_embd, d_head, bias=False)
        self.k = nn.Linear(n_embd, d_head, bias=False)
        self.v = nn.Linear(n_embd, d_head, bias=False)
        self.register_buffer("mask", torch.tril(torch.ones(block_size, block_size)))
        self.drop = nn.Dropout(dropout)
        self.ultimo_mapa = None

    def forward(self, x):
        B, T, C = x.shape
        q, k, v = self.q(x), self.k(x), self.v(x)
        scores = q @ k.transpose(-2, -1) / math.sqrt(k.shape[-1])      # QK^T / sqrt(d)
        scores = scores.masked_fill(self.mask[:T, :T] == 0, float("-inf"))
        pesos = F.softmax(scores, dim=-1)                                 # cada linha soma 1
        self.ultimo_mapa = pesos.detach()
        return self.drop(pesos) @ v

class MultiCabeca(nn.Module):
    def __init__(self):
        super().__init__()
        self.cabecas = nn.ModuleList([CabecaAtencao(n_embd // n_head) for _ in range(n_head)])
        self.proj = nn.Linear(n_embd, n_embd)
        self.drop = nn.Dropout(dropout)
    def forward(self, x):
        return self.drop(self.proj(torch.cat([h(x) for h in self.cabecas], dim=-1)))

class Bloco(nn.Module):
    """Atenção (comunicação entre tokens) + MLP (processamento de cada token)."""
    def __init__(self):
        super().__init__()
        self.ln1, self.ln2 = nn.LayerNorm(n_embd), nn.LayerNorm(n_embd)
        self.atencao = MultiCabeca()
        self.mlp = nn.Sequential(nn.Linear(n_embd, 4 * n_embd), nn.GELU(),
                                 nn.Linear(4 * n_embd, n_embd), nn.Dropout(dropout))
    def forward(self, x):
        x = x + self.atencao(self.ln1(x))   # conexão residual
        x = x + self.mlp(self.ln2(x))
        return x

class MicroGPT(nn.Module):
    def __init__(self):
        super().__init__()
        self.tok_emb = nn.Embedding(V, n_embd)            # embedding: token -> vetor
        self.pos_emb = nn.Embedding(block_size, n_embd)   # codificação posicional (aprendida)
        self.blocos = nn.Sequential(*[Bloco() for _ in range(n_layer)])
        self.ln_f = nn.LayerNorm(n_embd)
        self.saida = nn.Linear(n_embd, V)                 # logits: uma nota para cada token

    def forward(self, idx, alvos=None):
        B, T = idx.shape
        x = self.tok_emb(idx) + self.pos_emb(torch.arange(T, device=idx.device))
        x = self.blocos(x)
        logits = self.saida(self.ln_f(x))
        perda = None
        if alvos is not None:
            perda = F.cross_entropy(logits.view(B * T, V), alvos.view(B * T))
        return logits, perda

    @torch.no_grad()
    def gerar(self, idx, n_novos, temperatura=1.0, top_k=None):
        for _ in range(n_novos):
            logits, _ = self(idx[:, -block_size:])
            logits = logits[:, -1, :] / temperatura
            if top_k:
                v, _ = torch.topk(logits, top_k)
                logits[logits < v[:, [-1]]] = -float("inf")
            probs = F.softmax(logits, dim=-1)                    # probabilidades do próximo token
            prox = torch.multinomial(probs, num_samples=1)       # sorteio, não "o mais provável"
            idx = torch.cat([idx, prox], dim=1)
        return idx

modelo = MicroGPT().to(device)
print(f"{sum(p.numel() for p in modelo.parameters()):,} pesos (parâmetros)")

@torch.no_grad()
def escrever_ao_vivo(inicio_texto="ROMEO:", n=10000, temperatura=0.8, top_k=20, letras_por_segundo=525, atraso=0.0):
    """Escreve n caracteres, um de cada vez, e mostra o texto na tela enquanto ele é gerado,
    como o ChatGPT "digitando".
    letras_por_segundo: ritmo da escrita (525 é cerca de 25% mais rápido que a versão anterior no Mac);
    use None para a velocidade máxima."""
    # No Mac (MPS), sortear UMA letra por vez é mais rápido na CPU que na GPU:
    # a GPU compensa em lotes grandes (treino), não em passos minúsculos como este.
    gerador = copy.deepcopy(modelo).to("cpu") if device == "mps" else modelo
    gerador.eval()
    disp = next(gerador.parameters()).device
    idx = torch.tensor([encode(inicio_texto)], device=disp)
    sys.stdout.write(inicio_texto); sys.stdout.flush()
    pendente, ultimo_envio, t0 = "", time.time(), time.time()
    for i in range(n):
        # o modelo só enxerga as últimas block_size letras; guardar mais que isso só gasta memória
        idx = gerador.gerar(idx[:, -block_size:], 1, temperatura=temperatura, top_k=top_k)   # sorteia UM caractere
        pendente += itos[idx[0, -1].item()]
        if letras_por_segundo:   # segura o ritmo para a turma acompanhar
            espera = t0 + (i + 1) / letras_por_segundo - time.time()
            if espera > 0.005:
                time.sleep(espera)
        # envia para a tela a cada 0,1 s (enviar letra por letra trava a tela do Colab e do Jupyter)
        if time.time() - ultimo_envio > 0.1:
            sys.stdout.write(pendente); sys.stdout.flush()
            pendente, ultimo_envio = "", time.time()
        if atraso:
            time.sleep(atraso)   # ex.: atraso=0.02 deixa a escrita mais lenta, para a turma acompanhar
    sys.stdout.write(pendente + f"\n\n[{n} caracteres em {time.time() - t0:.1f} s]\n"); sys.stdout.flush()

# %% [markdown]
# ## 5. Antes do treino: o modelo só produz ruído

# %%
inicio = torch.tensor([encode("ROMEO:")], device=device)
print(decode(modelo.gerar(inicio, 150)[0].tolist()))

# %% [markdown]
# ## 6. Treinamento
# A cada passo: o modelo prevê o próximo token, a **função de perda** (entropia cruzada) mede o erro,
# a **retropropagação** calcula o gradiente e o otimizador ajusta os pesos (gradiente descendente).
# Acompanhamos a perda no treino e **fora da amostra** (validação) para detectar sobreajuste.

# %%
@torch.no_grad()
def avaliar_perda():
    modelo.eval()
    out = {}
    for split in ("treino", "validacao"):
        out[split] = torch.stack([modelo(*lote(split))[1] for _ in range(20)]).mean().item()
    modelo.train()
    return out

otim = torch.optim.AdamW(modelo.parameters(), lr=lr)
historico = []
amostras = {}
t0 = time.time()
for it in range(max_iters + 1):
    if it % eval_every == 0:
        p = avaliar_perda()
        historico.append((it, p["treino"], p["validacao"]))
        amostra = decode(modelo.gerar(inicio, 60, top_k=10)[0].tolist()).replace("\n", " ")
        amostras[it] = amostra
        print(f"passo {it:5d} | perda treino {p['treino']:.3f} | validação {p['validacao']:.3f} | {time.time()-t0:5.0f}s | {amostra}")
    x, y = lote("treino")
    _, perda = modelo(x, y)
    otim.zero_grad(set_to_none=True)
    perda.backward()
    otim.step()

# %%
import matplotlib.pyplot as plt
its, tr, va = zip(*historico)
plt.figure(figsize=(7, 4))
plt.plot(its, tr, "o-", label="treino")
plt.plot(its, va, "s-", label="validação (fora da amostra)")
plt.xlabel("passo de treinamento"); plt.ylabel("perda (entropia cruzada)")
plt.title("Curva de aprendizado: Shakespeare"); plt.legend(); plt.grid(alpha=0.3)
plt.savefig("curva_perda_shakespeare.png", dpi=150, bbox_inches="tight"); plt.show()

# %% [markdown]
# ## 7. Depois do treino: geração de texto

# %%
modelo.eval()
for temp in (0.5, 1.0):
    print(f"--- temperatura {temp} ---")
    print(decode(modelo.gerar(inicio, 300, temperatura=temp, top_k=20)[0].tolist()))
    print()

# %% [markdown]
# ### 7b. Geração longa, ao vivo
# O modelo escreve 10.000 caracteres (cerca de 330 linhas de peça), **uma letra de cada vez**, e cada letra aparece na tela assim que é sorteada.
# Repare: ele mantém o estilo (nomes de personagens, dois-pontos, versos curtos), mas **perde o fio da história**.
# Motivo: o contexto é de só 64 letras (`block_size`). Ele não "lembra" o que escreveu uma linha atrás.
# Os modelos comerciais enxergam centenas de milhares de tokens; por isso mantêm o assunto por páginas.

# %%
escrever_ao_vivo("ROMEO:", n=10000, temperatura=0.8)

# %% [markdown]
# ## 8. O próximo token é um sorteio
# Vemos as probabilidades do próximo caractere e sorteamos 10 vezes.
# Se um caractere tem 70%, ele sai em média 7 vezes em 10, mas não sempre.
# Com "my l", o modelo hesita entre **o** (*lord*, *love*), **i** (*liege*, *life*), **a** (*lady*) e **e** (*leave*): é o sorteio que decide.

# %%
contexto = "my l"   # vários finais possíveis: lord, love, liege, life, lady, leave...
logits, _ = modelo(torch.tensor([encode(contexto)], device=device))
probs = F.softmax(logits[0, -1], dim=-1)
top = torch.topk(probs, 5)
print(f"Contexto: '{contexto}'")
for p, i in zip(top.values, top.indices):
    print(f"  '{itos[i.item()]}'  {p.item():6.1%}")
sorteios = torch.multinomial(probs, 10, replacement=True)
print("10 sorteios:", [itos[i.item()] for i in sorteios])

# %% [markdown]
# ## 9. Olhando dentro da atenção
# Mapa de atenção de uma cabeça do último bloco: cada linha mostra para quais caracteres anteriores o token "olhou".

# %%
frase = "My good lord, I am the king"
modelo(torch.tensor([encode(frase)], device=device))
mapa = modelo.blocos[-1].atencao.cabecas[0].ultimo_mapa[0].cpu()
plt.figure(figsize=(7, 6))
plt.imshow(mapa, cmap="YlGnBu")
plt.xticks(range(len(frase)), list(frase)); plt.yticks(range(len(frase)), list(frase))
plt.title("Atenção: cabeça 0, último bloco"); plt.savefig("mapa_atencao_shakespeare.png", dpi=150, bbox_inches="tight"); plt.show()

# %% [markdown]
# ## 10. Lição: mais dados curam o sobreajuste
# Na versão com o corpus de avaliações (5 mil caracteres), a perda de treino ia quase a zero e a de validação subia depois do passo 200: o modelo **decorou** o texto.
# Aqui, com 1,1 milhão de caracteres, as duas curvas caem juntas: o modelo não consegue decorar e é obrigado a **generalizar** (aprender ortografia, nomes de personagens, ritmo dos versos).
# É o remédio mais eficaz contra o sobreajuste: mais dados. Os outros são modelo menor, mais `dropout` e parada antecipada.

# %%
import json
melhor = min(historico, key=lambda h: h[2])
print(f"menor perda de validação: {melhor[2]:.3f} no passo {melhor[0]}")
with open("resultado_microtransformer_shakespeare.json", "w", encoding="utf-8") as f:
    json.dump({"historico": historico, "amostras": amostras, "contexto": contexto,
               "top": [(itos[i.item()], p.item()) for p, i in zip(top.values, top.indices)],
               "sorteios": [itos[i.item()] for i in sorteios], "vocab": V,
               "parametros": sum(p.numel() for p in modelo.parameters()), "segundos": time.time() - t0,
               "dispositivo": device}, f, ensure_ascii=False, indent=1)

# %% [markdown]
# ## 11. Salvar o modelo treinado (para a aula)
# Treine antes da aula e salve. Na aula, se faltar tempo ou internet, basta carregar (célula 12) e gerar texto.

# %%
torch.save({"pesos": modelo.state_dict(), "vocab": vocab}, "microgpt_shakespeare.pt")
print("modelo salvo em microgpt_shakespeare.pt")

# %% [markdown]
# ## 12. Inferência: carregar o modelo salvo e gerar texto
# Rode as células 1 a 4 (importações, texto, tokenização, hiperparâmetros e modelo) e depois esta. Não precisa treinar de novo.

# %%
ckpt = torch.load("microgpt_shakespeare.pt", map_location=device)
modelo = MicroGPT().to(device)
modelo.load_state_dict(ckpt["pesos"])
modelo.eval()

def escrever(inicio_texto="ROMEO:", n=10000, temperatura=0.8):
    escrever_ao_vivo(inicio_texto, n=n, temperatura=temperatura)   # letra por letra, na tela

escrever("JULIET:", n=10000, temperatura=0.8)   # troque a fala inicial ao vivo: "KING RICHARD III:", "My lord", "First Citizen:"
