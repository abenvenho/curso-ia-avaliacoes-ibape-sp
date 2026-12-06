"""Imprime a primeira porta TCP livre a partir de 8501.

Usado pelo iniciar_app.command: se outro app Streamlit já estiver usando a
8501, o AVM didático sobe na 8502 (ou na próxima livre) em vez de falhar.
Só usa a biblioteca padrão do Python.
"""
import socket

PRIMEIRA, ULTIMA = 8501, 8600

for porta in range(PRIMEIRA, ULTIMA + 1):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", porta))
    except OSError:
        continue  # porta ocupada, tenta a próxima
    finally:
        s.close()
    print(porta)
    break
