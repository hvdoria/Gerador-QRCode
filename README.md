# Gerador de QR Code

Aplicativo desktop em Python (CustomTkinter) para gerar QR Codes de texto/URL ou de redes WiFi, com pré-visualização em tempo real e exportação para imagem.

## Funcionalidades

- **Aba Texto / URL**: gera QR Code a partir de qualquer texto (URLs, e-mails, telefones etc.).
- **Aba WiFi**: gera QR Code de conexão WiFi (SSID, senha, segurança WPA/WPA2, WEP ou sem senha, rede oculta).
- **Detectar rede WiFi atual** (somente Windows): preenche SSID e, quando possível, a senha salva no perfil, via `netsh wlan`.
- **Aba Ler QR**: lê um QR Code pela câmera ou por uma imagem (arquivo, `Ctrl+V` ou botão de colar) e mostra o texto, o link ou os dados da rede WiFi. Depois de ler, **Nova leitura** retoma na hora; sem uso, a câmera desliga em 30 segundos. Tudo é processado no computador; nenhuma imagem é salva ou enviada.
- Nível de correção de erro (L / M / Q / H), tamanho do módulo (5–20) e borda (0–10).
- Cores personalizáveis do QR Code e do fundo.
- Pré-visualização atualizada automaticamente a cada alteração.
- Salvar como PNG ou JPEG.
- Tema claro/escuro: segue o sistema por padrão, com opção de fixar um dos dois.

## Requisitos

- Python 3 com Tkinter (incluído no instalador oficial do Python para Windows/macOS; no Linux pode exigir o pacote `python3-tk`).
- Bibliotecas: `qrcode`, `Pillow`, `customtkinter`, `opencv-python-headless` (câmera) e `zxing-cpp` (leitura).

A detecção automática de WiFi usa `netsh`, disponível apenas no Windows. Em outros sistemas, o restante do aplicativo funciona, mas o SSID e a senha devem ser digitados manualmente.

## Instalação

```bash
pip install "qrcode[pil]" customtkinter opencv-python-headless zxing-cpp
```

(`qrcode[pil]` instala também o Pillow.)

## Execução

```bash
python gerador_qrcode.py
```

## Uso

1. Escolha a aba **Texto / URL** ou **WiFi** e preencha os dados.
2. Ajuste correção de erro, tamanho, borda e cores, se desejar.
3. Clique em **Salvar QR Code** e escolha o destino (PNG ou JPEG).

Para ler um código, use a aba **Ler QR** e clique em **Iniciar câmera**, **Abrir imagem** ou **Colar imagem**.
