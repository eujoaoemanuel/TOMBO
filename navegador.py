"""TOMBO no navegador — a mesma tela do app, em http://127.0.0.1, sem instalar nada além do Python.

Rodar do código:  python navegador.py   (precisa de: pip install -r requirements.txt)
No Windows dá para dar dois cliques em navegador.bat, que prepara tudo na primeira vez.
"""

from tombo.app.navegador import main

if __name__ == "__main__":
    main()
