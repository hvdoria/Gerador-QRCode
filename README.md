# Gerador de QR Code

Aplicativo desktop em Python (CustomTkinter) para gerar QR Codes de texto/URL ou de redes WiFi, com pré-visualização em tempo real e exportação para imagem.

## Funcionalidades

- **Aba Texto / URL**: gera QR Code a partir de qualquer texto (URLs, e-mails, telefones etc.).
- **Aba WiFi**: gera QR Code de conexão WiFi (SSID, senha, segurança WPA/WPA2, WEP ou sem senha, rede oculta).
- **Detectar rede WiFi atual** (somente Windows): preenche SSID e, quando possível, a senha salva no perfil, via `netsh wlan`.
- Nível de correção de erro (L / M / Q / H), tamanho do módulo (5–20) e borda (0–10).
- Cores personalizáveis do QR Code e do fundo.
- Pré-visualização atualizada automaticamente a cada alteração.
- Salvar como PNG ou JPEG.
- Tema claro/escuro: segue o sistema por padrão, com opção de fixar um dos dois.

## Requisitos

- Python 3 com Tkinter (incluído no instalador oficial do Python para Windows/macOS; no Linux pode exigir o pacote `python3-tk`).
- Bibliotecas: `qrcode`, `Pillow` e `customtkinter`.

A detecção automática de WiFi usa `netsh`, disponível apenas no Windows. Em outros sistemas, o restante do aplicativo funciona, mas o SSID e a senha devem ser digitados manualmente.

## Instalação

```bash
pip install "qrcode[pil]" customtkinter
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
