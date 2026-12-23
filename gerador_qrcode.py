import re
import subprocess
import threading
import time
import webbrowser
from tkinter import filedialog, messagebox, colorchooser

import customtkinter as ctk
import qrcode
from PIL import Image, ImageDraw, ImageGrab, ImageOps, ImageTk


# ── Paleta ────────────────────────────────────────────────────────────────────
# Cada cor é um par (claro, escuro); o CustomTkinter troca sozinho com o tema.
COR = {
    "fundo":        ("#F1F3F8", "#12141A"),
    "cartao":       ("#FFFFFF", "#1C1F28"),
    "campo":        ("#F7F8FB", "#262A35"),
    "borda":        ("#DDE1EA", "#343947"),
    "hover":        ("#E8EBF3", "#303543"),
    "texto":        ("#1B1F2B", "#EEF0F5"),
    "texto_suave":  ("#626A7D", "#A0A8BA"),
    "acento":       ("#4F46E5", "#6366F1"),
    "acento_hover": ("#4338CA", "#4F46E5"),
    "trilho":       ("#DDE1EA", "#3A4050"),
    "erro":         ("#C62828", "#FF8A80"),
    "sucesso":      ("#1B7F46", "#6EDB9A"),
}

FONTE = "Segoe UI"
TAM_PREVIEW = 340
LARGURA_LEITURA = 390
ESPERA_CAMERA = 30  # segundos ligada após ler, à espera de uma nova leitura
ATRASO_MS = 120

ABA_TEXTO, ABA_WIFI, ABA_LER = "Texto / URL", "WiFi", "Ler QR"
CORRECAO = {
    "Baixa": qrcode.constants.ERROR_CORRECT_L,
    "Média": qrcode.constants.ERROR_CORRECT_M,
    "Alta":  qrcode.constants.ERROR_CORRECT_Q,
    "Máx":   qrcode.constants.ERROR_CORRECT_H,
}
SEGURANCA = {"WPA/WPA2": "WPA", "WEP": "WEP", "Sem senha": "nopass"}
MODOS = {"Sistema": "system", "Claro": "light", "Escuro": "dark"}
MSG_VAZIO = "Preencha os dados\npara gerar o QR Code"
MSG_LER = "Inicie a câmera ou abra uma imagem\npara ler um QR Code"
MSG_SEM_CAMERA = ("Não foi possível usar a câmera.\n\n"
                  "Verifique se ela está conectada, se outro app\n"
                  "a está usando e se o Windows permite o acesso\n"
                  "(Configurações > Privacidade > Câmera).")


# ── Leitura ───────────────────────────────────────────────────────────────────
# OpenCV (câmera) e ZXing (leitura) são importados dentro das funções para não
# atrasar a abertura do app.
def decodificar(imagem):
    """Lê um QR numa imagem do Pillow ou matriz. Devolve (texto, cantos) ou
    ("", None)."""
    # O leitor do OpenCV falha com QR estilizado (pontos redondos, logo no meio)
    import zxingcpp
    for lido in zxingcpp.read_barcodes(imagem,
                                       formats=zxingcpp.BarcodeFormat.QRCode):
        try:
            texto = lido.bytes.decode("utf-8")
        except UnicodeDecodeError:
            texto = lido.text
        if texto:
            p = lido.position
            return texto, [(c.x, c.y) for c in (p.top_left, p.top_right,
                                                p.bottom_right, p.bottom_left)]
    return "", None


def ler_imagem(img):
    """Lê o QR de uma imagem do Pillow, tentando variações se preciso."""
    cinza = img.convert("L")
    # A margem ajuda com imagens recortadas rente ao código.
    margem = ImageOps.expand(cinza, max(20, min(cinza.size) // 8), fill=255)
    tentativas = [cinza, margem]
    if min(cinza.size) < 700:
        tentativas.append(margem.resize((margem.width * 3, margem.height * 3),
                                        Image.BICUBIC))
    for tentativa in tentativas:
        texto, _ = decodificar(tentativa)
        if texto:
            return texto
    return ""


def interpretar_wifi(texto):
    """Campos de um QR de WiFi ({"S": rede, "P": senha, ...}) ou None."""
    if not texto.upper().startswith("WIFI:"):
        return None
    campos = {}
    for parte in re.findall(r"((?:\\.|[^;\\])+);?", texto[5:], re.DOTALL):
        chave, sep, valor = parte.partition(":")
        if sep:
            campos.setdefault(chave.upper(), re.sub(r"\\(.)", r"\1", valor,
                                                    flags=re.DOTALL))
    return campos if campos.get("S") else None


class Camera(threading.Thread):
    """Captura e decodifica em segundo plano. Não toca na interface: ela consulta
    `quadro`, `texto` e `falhou` periodicamente. Depois de ler, fica em espera
    por ESPERA_CAMERA segundos e então se desliga."""

    def __init__(self, indice):
        super().__init__(daemon=True)
        self.indice = indice
        self.quadro = None
        self.texto = ""
        self.falhou = False
        self.repetido = False  # o QR à vista é o que acabou de ser lido
        self._ignorar = ""
        self._visto = 0.0
        self._parar = threading.Event()
        self._retomar = threading.Event()

    def parar(self):
        self._parar.set()

    def nova_leitura(self):
        # Sem isso, o QR ainda à frente da câmera seria relido no mesmo instante
        self._ignorar = self.texto
        self._visto = time.monotonic()
        self.quadro = None
        self.texto = ""
        self._retomar.set()

    def _ja_lido(self, texto):
        """Ignora o último QR até ele sair da vista por um momento."""
        agora = time.monotonic()
        if texto and texto == self._ignorar:
            self._visto = agora
            return True
        if texto or agora - self._visto > 0.5:
            self._ignorar = ""
        return False

    def _esperar(self, captura):
        """True se pediram nova leitura; False se é para desligar."""
        limite = time.monotonic() + ESPERA_CAMERA
        while not self._parar.is_set() and time.monotonic() < limite:
            if self._retomar.is_set():
                return True
            captura.grab()  # descarta quadros, para não retomar com um antigo
            self._parar.wait(0.02)
        return False

    def run(self):
        captura = None
        try:
            import cv2
            captura = cv2.VideoCapture(self.indice)
            if not captura.isOpened() and self.indice > 0:
                self.indice = 0  # passou da última câmera: volta à primeira
                captura = cv2.VideoCapture(0)
            captura.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
            captura.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
            # MJPG dá mais quadros por segundo em 720p. Precisa vir depois do
            # tamanho: no DirectShow, mudar o tamanho desfaz o formato.
            captura.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter.fourcc(*"MJPG"))
            erros = 0
            while not self._parar.is_set():
                ok, matriz = captura.read()
                if not ok:
                    erros += 1
                    if erros > 20 or not captura.isOpened():
                        self.falhou = True
                        return
                    self._parar.wait(0.05)
                    continue
                erros = 0
                img = Image.fromarray(cv2.cvtColor(matriz, cv2.COLOR_BGR2RGB))
                texto, cantos = decodificar(img)
                self.repetido = self._ja_lido(texto)
                if self.repetido:
                    texto = ""
                if texto:
                    ImageDraw.Draw(img).line(cantos + cantos[:2], fill="#22C55E",
                                             width=8, joint="curve")
                # Espelhada, como em qualquer prévia de webcam
                self.quadro = ImageOps.mirror(img)
                if texto:
                    self._retomar.clear()
                    self.texto = texto
                    if not self._esperar(captura):
                        return
        except Exception:
            self.falhou = True
        finally:
            if captura is not None:
                captura.release()


class GeradorQRCode:
    def __init__(self, root):
        self.root = root
        self.root.title("Gerador de QR Code")
        self.root.configure(fg_color=COR["fundo"])

        self.qr_pil = None
        self.cor_frente = "#000000"
        self.cor_fundo = "#FFFFFF"
        self._tarefa = None
        self.camera = None
        self._indice_camera = 0
        self.texto_lido = ""

        self._build_ui()
        self._centralizar(960, 620)
        self._trocar_aba(ABA_TEXTO)
        # O CustomTkinter define o próprio ícone logo após abrir; aplicar depois.
        self.root.after(300, self._definir_icone)
        self.root.protocol("WM_DELETE_WINDOW", self._fechar)
        self.root.bind("<Control-v>", self._ao_colar)

    # ── Janela ─────────────────────────────────────────────────────────────────
    def _centralizar(self, w, h):
        self.root.update_idletasks()
        # geometry() do CustomTkinter escala o tamanho, mas não a posição
        escala = ctk.ScalingTracker.get_window_scaling(self.root)
        x = int((self.root.winfo_screenwidth() - w * escala) / 2)
        y = int((self.root.winfo_screenheight() - h * escala) / 2.4)
        self.root.geometry(f"{w}x{h}+{max(x, 0)}+{max(y, 0)}")
        self.root.minsize(w, h)

    def _definir_icone(self):
        img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((0, 0, 63, 63), 14, fill=COR["acento"][0])
        for x, y in ((12, 12), (36, 12), (12, 36)):
            d.rectangle((x, y, x + 16, y + 16), outline="white", width=4)
        for x, y in ((36, 36), (46, 46), (36, 46)):
            d.rectangle((x, y, x + 6, y + 6), fill="white")
        self._icone = ImageTk.PhotoImage(img)
        self.root.iconphoto(True, self._icone)

    # ── Componentes reutilizáveis ──────────────────────────────────────────────
    def _fonte(self, tamanho=13, peso="normal"):
        return ctk.CTkFont(FONTE, tamanho, peso)

    def _cartao(self, pai):
        return ctk.CTkFrame(pai, fg_color=COR["cartao"], corner_radius=14,
                            border_width=1, border_color=COR["borda"])

    def _rotulo(self, pai, texto, suave=False):
        return ctk.CTkLabel(pai, text=texto, height=20, anchor="w",
                            font=self._fonte(12, "normal" if suave else "bold"),
                            text_color=COR["texto_suave" if suave else "texto"])

    def _entrada(self, pai, variavel, **kw):
        return ctk.CTkEntry(pai, textvariable=variavel, height=34,
                            corner_radius=8, border_width=1,
                            fg_color=COR["campo"], border_color=COR["borda"],
                            text_color=COR["texto"], font=self._fonte(), **kw)

    def _botao_neutro(self, pai, texto, comando, **kw):
        return ctk.CTkButton(pai, text=texto, command=comando, height=34,
                             corner_radius=8, border_width=1,
                             fg_color=COR["campo"], hover_color=COR["hover"],
                             border_color=COR["borda"],
                             text_color=COR["texto"], font=self._fonte(), **kw)

    def _segmentos(self, pai, valores, comando, inicial=None, sobre="cartao"):
        seg = ctk.CTkSegmentedButton(
            pai, values=valores, height=34, corner_radius=8,
            fg_color=COR["hover"], unselected_color=COR["hover"],
            unselected_hover_color=COR["borda"],
            selected_color=COR["acento"],
            selected_hover_color=COR["acento_hover"],
            text_color=COR["texto"], font=self._fonte())

        def ao_mudar(valor):
            self._pintar_segmentos(seg)
            comando(valor)

        seg.configure(command=ao_mudar)
        seg.set(inicial or valores[0])
        # Em escalas fracionárias (125%, 150%) sobra 1 px na borda direita;
        # com a cor do que está atrás ele não aparece.
        seg._buttons_dict[valores[-1]].configure(bg_color=COR[sobre])
        self._pintar_segmentos(seg)
        return seg

    def _pintar_segmentos(self, seg):
        # O componente só aceita uma cor de texto para todos os itens; o
        # selecionado precisa de texto branco para ter contraste com o acento.
        for valor, botao in seg._buttons_dict.items():
            botao.configure(text_color="#FFFFFF" if valor == seg.get()
                            else COR["texto"])

    def _deslizante(self, pai, titulo, de, ate, inicial, unidade):
        frame = ctk.CTkFrame(pai, fg_color="transparent")
        frame.grid_columnconfigure(0, weight=1)
        self._rotulo(frame, titulo).grid(row=0, column=0, sticky="w")
        lbl_valor = self._rotulo(frame, f"{inicial} {unidade}", suave=True)
        lbl_valor.grid(row=0, column=1, sticky="e")
        var = ctk.IntVar(value=inicial)

        def ao_mudar(*_):
            lbl_valor.configure(text=f"{var.get()} {unidade}")
            self._agendar()

        var.trace_add("write", ao_mudar)
        ctk.CTkSlider(frame, from_=de, to=ate, number_of_steps=ate - de,
                      variable=var, height=18, width=120,
                      fg_color=COR["trilho"], progress_color=COR["acento"],
                      button_color=COR["acento"],
                      button_hover_color=COR["acento_hover"]
                      ).grid(row=1, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        return frame, var

    # ── Build UI ───────────────────────────────────────────────────────────────
    def _build_ui(self):
        self.root.grid_columnconfigure(0, weight=1, uniform="painel")
        self.root.grid_columnconfigure(1, weight=1, uniform="painel")
        self.root.grid_rowconfigure(1, weight=1)

        # Cabeçalho
        header = ctk.CTkFrame(self.root, fg_color="transparent")
        header.grid(row=0, column=0, columnspan=2, sticky="ew",
                    padx=24, pady=(16, 12))
        ctk.CTkLabel(header, text="Gerador de QR Code",
                     font=self._fonte(22, "bold"),
                     text_color=COR["texto"]).pack(side="left")
        self.seg_tema = self._segmentos(header, list(MODOS), self._mudar_tema,
                                        sobre="fundo")
        self.seg_tema.pack(side="right")

        # Coluna esquerda: conteúdo + aparência
        esquerda = ctk.CTkFrame(self.root, fg_color="transparent")
        esquerda.grid(row=1, column=0, sticky="nsew", padx=(24, 8), pady=(0, 24))
        esquerda.grid_columnconfigure(0, weight=1)
        esquerda.grid_rowconfigure(0, weight=1)
        self._build_conteudo(esquerda)
        self._build_opcoes(esquerda)

        self._build_preview()

    def _build_conteudo(self, pai):
        cartao = self._cartao(pai)
        cartao.grid(row=0, column=0, sticky="nsew")
        cartao.grid_columnconfigure(0, weight=1)
        cartao.grid_rowconfigure(1, weight=1)

        self.seg_aba = self._segmentos(cartao, [ABA_TEXTO, ABA_WIFI, ABA_LER],
                                       self._trocar_aba)
        self.seg_aba.grid_columnconfigure((0, 1, 2), uniform="aba")
        self.seg_aba.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 10))

        # As abas ocupam a mesma célula: a janela não muda de tamanho.
        self.abas = {ABA_TEXTO: self._build_tab_texto(cartao),
                     ABA_WIFI: self._build_tab_wifi(cartao),
                     ABA_LER: self._build_tab_ler(cartao)}
        for aba in self.abas.values():
            aba.grid(row=1, column=0, sticky="nsew", padx=16, pady=(0, 14))

    def _trocar_aba(self, nome):
        for chave, aba in self.abas.items():
            if chave == nome:
                aba.grid()
            else:
                aba.grid_remove()
        self._parar_camera()
        if nome == ABA_LER:
            # Opções e botão de salvar só valem para gerar
            self.cartao_opcoes.grid_remove()
            self.btn_salvar.grid_remove()
            self._limpar_leitura()
            self._mostrar_aviso(MSG_LER)
        else:
            self.cartao_opcoes.grid()
            self.btn_salvar.grid()
            self._gerar()

    # ── Aba Texto ──────────────────────────────────────────────────────────────
    def _build_tab_texto(self, pai):
        aba = ctk.CTkFrame(pai, fg_color="transparent")
        aba.grid_columnconfigure(0, weight=1)
        aba.grid_rowconfigure(1, weight=1)

        self._rotulo(aba, "Conteúdo").grid(row=0, column=0, sticky="w")
        self.txt_conteudo = ctk.CTkTextbox(
            aba, height=120, wrap="word", corner_radius=8, border_width=1,
            fg_color=COR["campo"], border_color=COR["borda"],
            text_color=COR["texto"], font=self._fonte())
        self.txt_conteudo.grid(row=1, column=0, sticky="nsew", pady=(4, 4))
        # <<Modified>> também cobre colar com o mouse, desfazer etc.
        self.txt_conteudo.bind("<<Modified>>", self._ao_modificar_texto)
        self._rotulo(aba, "Cole URLs, textos, e-mails, telefones…",
                     suave=True).grid(row=2, column=0, sticky="w")
        return aba

    def _ao_modificar_texto(self, _evento):
        if self.txt_conteudo.edit_modified():
            self.txt_conteudo.edit_modified(False)
            self._agendar()

    # ── Aba WiFi ───────────────────────────────────────────────────────────────
    def _build_tab_wifi(self, pai):
        aba = ctk.CTkFrame(pai, fg_color="transparent")
        aba.grid_columnconfigure(0, weight=1)

        self._botao_neutro(aba, "Detectar rede WiFi atual", self._detectar_wifi
                           ).grid(row=0, column=0, columnspan=2, sticky="ew",
                                  pady=(0, 8))

        self._rotulo(aba, "Nome da rede (SSID)").grid(row=1, column=0, sticky="w")
        self.var_ssid = ctk.StringVar()
        self.var_ssid.trace_add("write", self._agendar)
        self._entrada(aba, self.var_ssid).grid(
            row=2, column=0, columnspan=2, sticky="ew", pady=(2, 8))

        self._rotulo(aba, "Senha").grid(row=3, column=0, sticky="w")
        self.var_senha = ctk.StringVar()
        self.var_senha.trace_add("write", self._agendar)
        self.entry_senha = self._entrada(aba, self.var_senha, show="●")
        self.entry_senha.grid(row=4, column=0, sticky="ew", pady=(2, 10))
        self.btn_mostrar = self._botao_neutro(aba, "Mostrar", self._toggle_senha,
                                              width=84)
        self.btn_mostrar.grid(row=4, column=1, padx=(8, 0), pady=(2, 10))

        rodape = ctk.CTkFrame(aba, fg_color="transparent")
        rodape.grid(row=5, column=0, columnspan=2, sticky="ew")
        self.seg_seg = self._segmentos(rodape, list(SEGURANCA),
                                       lambda _v: self._gerar())
        self.seg_seg.pack(side="left")
        self.var_oculta = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(rodape, text="Rede oculta", variable=self.var_oculta,
                        command=self._gerar, font=self._fonte(12),
                        text_color=COR["texto"], border_color=COR["texto_suave"],
                        fg_color=COR["acento"], hover_color=COR["acento_hover"],
                        checkbox_width=20, checkbox_height=20, border_width=2,
                        corner_radius=5, width=100).pack(side="right")
        return aba

    def _toggle_senha(self):
        oculta = self.entry_senha.cget("show") != ""
        self.entry_senha.configure(show="" if oculta else "●")
        self.btn_mostrar.configure(text="Ocultar" if oculta else "Mostrar")

    @staticmethod
    def _netsh_wlan(*args):
        """Saída do netsh: UTF-8 ou cp850, conforme a versão do Windows."""
        saida = subprocess.run(["netsh", "wlan", *args], capture_output=True).stdout
        try:
            return saida.decode("utf-8")
        except UnicodeDecodeError:
            return saida.decode("cp850")

    def _detectar_wifi(self):
        try:
            m = re.search(r"SSID\s*:\s(.+)", self._netsh_wlan("show", "interfaces"))
            if not m:
                messagebox.showwarning("WiFi", "Nenhuma rede WiFi conectada encontrada.")
                return
            ssid = m.group(1).strip()
            self.var_ssid.set(ssid)

            perfil = self._netsh_wlan("show", "profile", f"name={ssid}", "key=clear")
            # Maiúsculas variam entre versões ("da chave" / "da Chave")
            sm = re.search(r"(?:Conte[uú]do da chave|Key Content)\s*:\s(.+)",
                           perfil, re.IGNORECASE)
            if sm:
                self.var_senha.set(sm.group(1).rstrip("\r\n"))
            else:
                self.var_senha.set("")
                messagebox.showinfo("WiFi",
                    f"Rede '{ssid}' detectada.\n"
                    "Senha não lida automaticamente — insira manualmente.")
            self._gerar()
        except Exception as e:
            messagebox.showerror("Erro", f"Não foi possível detectar o WiFi:\n{e}")

    # ── Aba Ler QR ─────────────────────────────────────────────────────────────
    def _build_tab_ler(self, pai):
        aba = ctk.CTkFrame(pai, fg_color="transparent")
        aba.grid_columnconfigure((0, 1), weight=1, uniform="ler")
        aba.grid_rowconfigure(4, weight=1)

        self.btn_camera = ctk.CTkButton(
            aba, text="Iniciar câmera", command=self._alternar_camera, height=40,
            corner_radius=8, font=self._fonte(14, "bold"), text_color="#FFFFFF",
            fg_color=COR["acento"], hover_color=COR["acento_hover"])
        self.btn_camera.grid(row=0, column=0, columnspan=2, sticky="ew")
        self.btn_trocar = self._botao_neutro(aba, "Trocar câmera",
                                             self._trocar_camera)
        self.btn_trocar.grid(row=0, column=1, sticky="nsew", padx=(4, 0))
        self.btn_trocar.grid_remove()

        self._botao_neutro(aba, "Abrir imagem", self._abrir_imagem).grid(
            row=1, column=0, sticky="ew", padx=(0, 4), pady=(8, 0))
        self._botao_neutro(aba, "Colar imagem", self._colar_imagem).grid(
            row=1, column=1, sticky="ew", padx=(4, 0), pady=(8, 0))
        self._rotulo(aba, "Também dá para colar um print com Ctrl+V.",
                     suave=True).grid(row=2, column=0, columnspan=2,
                                      sticky="w", pady=(4, 10))

        self.lbl_resultado = self._rotulo(aba, "Conteúdo lido")
        self.lbl_resultado.grid(row=3, column=0, columnspan=2, sticky="w")
        self.txt_lido = ctk.CTkTextbox(
            aba, height=120, wrap="word", corner_radius=8, border_width=1,
            fg_color=COR["campo"], border_color=COR["borda"],
            text_color=COR["texto"], font=self._fonte(), state="disabled")
        self.txt_lido.grid(row=4, column=0, columnspan=2, sticky="nsew",
                           pady=(4, 8))

        self.btn_copiar = self._botao_neutro(aba, "Copiar",
                                             lambda: self._copiar(self.texto_lido))
        self.btn_copiar.grid(row=5, column=0, sticky="ew", padx=(0, 4))
        # Muda conforme o conteúdo: abrir link ou copiar a senha do WiFi
        self.btn_acao = self._botao_neutro(aba, "Abrir link", None)
        self.btn_acao.grid(row=5, column=1, sticky="ew", padx=(4, 0))
        return aba

    def _escrever_lido(self, texto):
        self.txt_lido.configure(state="normal")
        self.txt_lido.delete("1.0", "end")
        self.txt_lido.insert("1.0", texto)
        self.txt_lido.configure(state="disabled")

    def _limpar_leitura(self):
        self.texto_lido = ""
        self.lbl_resultado.configure(text="Conteúdo lido")
        self._escrever_lido("")
        self.btn_copiar.configure(state="disabled")
        self.btn_acao.grid_remove()

    def _mostrar_leitura(self, texto):
        self.texto_lido = texto
        self.btn_copiar.configure(state="normal")
        wifi = interpretar_wifi(texto)
        if wifi:
            senha = wifi.get("P", "")
            self.lbl_resultado.configure(text="Rede WiFi")
            self._escrever_lido(f"Rede: {wifi['S']}\n"
                                f"Senha: {senha or '(sem senha)'}\n"
                                f"Segurança: {wifi.get('T') or 'nopass'}")
            if senha:
                self.btn_acao.configure(text="Copiar senha",
                                        command=lambda: self._copiar(senha))
                self.btn_acao.grid()
        else:
            self._escrever_lido(texto)
            # O link nunca abre sozinho: a pessoa vê o endereço antes.
            if re.fullmatch(r"https?://\S+", texto, re.IGNORECASE):
                self.lbl_resultado.configure(text="Link")
                self.btn_acao.configure(text="Abrir link",
                                        command=lambda: webbrowser.open(texto))
                self.btn_acao.grid()
        self._status("✓ QR Code lido", "sucesso")

    def _status(self, texto, cor="texto_suave"):
        self.lbl_status.configure(text=texto, text_color=COR[cor])

    def _copiar(self, texto):
        self.root.clipboard_clear()
        self.root.clipboard_append(texto)
        self._status("✓ Copiado", "sucesso")

    # Imagem
    def _abrir_imagem(self):
        caminho = filedialog.askopenfilename(
            title="Abrir imagem com QR Code",
            filetypes=[("Imagens", "*.png *.jpg *.jpeg *.bmp *.gif *.webp *.tif *.tiff"),
                       ("Todos", "*.*")])
        if caminho:
            self._ler_arquivo(caminho)

    def _ler_arquivo(self, caminho):
        try:
            with Image.open(caminho) as img:
                self._ler_e_mostrar(img)
        except Exception:
            self._parar_camera()
            self._limpar_leitura()
            self._mostrar_aviso("Não foi possível abrir essa imagem.", "erro")

    def _colar_imagem(self):
        try:
            conteudo = ImageGrab.grabclipboard()
        except Exception:
            conteudo = None
        if isinstance(conteudo, Image.Image):
            self._ler_e_mostrar(conteudo)
        elif conteudo:  # arquivos copiados no Explorador
            self._ler_arquivo(conteudo[0])
        else:
            self._status("Não há imagem na área de transferência", "erro")

    def _ao_colar(self, _evento):
        if self.seg_aba.get() == ABA_LER:
            self._colar_imagem()

    def _ler_e_mostrar(self, img):
        self._parar_camera()
        self._limpar_leitura()
        # Orientação da foto e fundo branco no lugar da transparência
        img = ImageOps.exif_transpose(img).convert("RGBA")
        img = Image.alpha_composite(Image.new("RGBA", img.size, "white"),
                                    img).convert("RGB")
        self._mostrar_ajustada(img)
        texto = ler_imagem(img)
        if texto:
            self._mostrar_leitura(texto)
        else:
            self._status("Nenhum QR Code encontrado na imagem", "erro")

    def _mostrar_ajustada(self, img):
        fator = min(LARGURA_LEITURA / img.width, TAM_PREVIEW / img.height)
        self._mostrar_imagem(img, (max(1, round(img.width * fator)),
                                   max(1, round(img.height * fator))))

    # Câmera
    def _alternar_camera(self):
        if self.camera and self.camera.texto:
            self._nova_leitura()
        elif self.camera:
            self._parar_camera()
            self._mostrar_aviso(MSG_LER)
        else:
            self._iniciar_camera()

    def _nova_leitura(self):
        self._limpar_leitura()
        self._botoes_camera("Parar câmera", "Trocar câmera", self._trocar_camera)
        self.root.after_cancel(self._tarefa_espera)
        self.camera.nova_leitura()
        self._acompanhar_camera(self.camera, None)

    def _encerrar_espera(self):
        # Mantém o resultado na tela; o próximo clique liga a câmera de novo
        self._parar_camera()
        self.btn_camera.configure(text="Nova leitura")

    def _botoes_camera(self, principal, secundario, comando):
        self.btn_camera.configure(text=principal)
        self.btn_camera.grid_configure(columnspan=1, padx=(0, 4))
        self.btn_trocar.configure(text=secundario, command=comando)
        self.btn_trocar.grid()

    def _trocar_camera(self):
        self._parar_camera()
        self._indice_camera += 1  # Camera volta à primeira se não existir
        self._iniciar_camera()

    def _iniciar_camera(self):
        self._limpar_leitura()
        self._mostrar_aviso("Abrindo a câmera…")
        self._botoes_camera("Parar câmera", "Trocar câmera", self._trocar_camera)
        self.camera = Camera(self._indice_camera)
        self.camera.start()
        self._acompanhar_camera(self.camera, None)

    def _parar_camera(self):
        self.btn_camera.configure(text="Iniciar câmera")
        if not self.camera:
            return
        self._indice_camera = self.camera.indice
        self.camera.parar()
        self.camera.join(timeout=2)  # libera o aparelho antes de seguir
        self.camera = None
        self.btn_camera.grid_configure(columnspan=2, padx=0)
        self.btn_trocar.grid_remove()

    def _acompanhar_camera(self, camera, anterior):
        if camera is not self.camera:
            return  # parada ou trocada
        ativa = camera.is_alive()  # antes do resto: ela pode terminar no meio
        texto, falhou, quadro = camera.texto, camera.falhou, camera.quadro
        if quadro is not None and quadro is not anterior:
            self._mostrar_ajustada(quadro)
            self._status("Este já foi lido. Mostre o próximo QR Code"
                         if camera.repetido else "Aponte a câmera para o QR Code")
        if texto:
            self._botoes_camera("Nova leitura", "Desligar câmera",
                                self._encerrar_espera)
            self._mostrar_leitura(texto)
            self._aguardar_nova_leitura(camera)
        elif falhou:
            self._parar_camera()
            self._mostrar_aviso(MSG_SEM_CAMERA, "erro")
        elif not ativa:  # a espera acabou bem na hora do clique
            self._parar_camera()
            self._iniciar_camera()
        else:
            self.root.after(30, self._acompanhar_camera, camera, quadro)

    def _aguardar_nova_leitura(self, camera):
        if camera is not self.camera:
            return
        if camera.is_alive():
            self._tarefa_espera = self.root.after(
                50, self._aguardar_nova_leitura, camera)
        else:
            self._encerrar_espera()

    def _fechar(self):
        self._parar_camera()
        self.root.destroy()

    # ── Opções compartilhadas ──────────────────────────────────────────────────
    def _build_opcoes(self, pai):
        cartao = self.cartao_opcoes = self._cartao(pai)
        cartao.grid(row=1, column=0, sticky="ew", pady=(12, 0))
        cartao.grid_columnconfigure((0, 1), weight=1, uniform="opcao")

        self._rotulo(cartao, "Correção de erro").grid(
            row=0, column=0, columnspan=2, sticky="w", padx=16, pady=(12, 0))
        self.seg_correcao = self._segmentos(cartao, list(CORRECAO),
                                            lambda _v: self._gerar(),
                                            inicial="Média")
        self.seg_correcao.grid(row=1, column=0, columnspan=2, sticky="ew",
                               padx=16, pady=(4, 10))

        f_tam, self.var_tamanho = self._deslizante(
            cartao, "Tamanho do módulo", 5, 20, 10, "px")
        f_tam.grid(row=2, column=0, sticky="ew", padx=(16, 10))
        f_borda, self.var_borda = self._deslizante(
            cartao, "Borda", 0, 10, 4, "mód.")
        f_borda.grid(row=2, column=1, sticky="ew", padx=(10, 16))

        self.btn_cor_frente = self._botao_neutro(
            cartao, "Cor do QR", self._escolher_cor_frente,
            image=self._amostra(self.cor_frente), anchor="w")
        self.btn_cor_frente.grid(row=3, column=0, sticky="ew",
                                 padx=(16, 10), pady=(12, 14))
        self.btn_cor_fundo = self._botao_neutro(
            cartao, "Cor de fundo", self._escolher_cor_fundo,
            image=self._amostra(self.cor_fundo), anchor="w")
        self.btn_cor_fundo.grid(row=3, column=1, sticky="ew",
                                padx=(10, 16), pady=(12, 14))

    def _amostra(self, cor):
        """Quadradinho com a cor escolhida, para o botão continuar legível."""
        img = Image.new("RGBA", (72, 72), (0, 0, 0, 0))
        ImageDraw.Draw(img).rounded_rectangle((2, 2, 69, 69), 16, fill=cor,
                                              outline="#8A91A3", width=4)
        return ctk.CTkImage(img, size=(18, 18))

    # ── Preview ────────────────────────────────────────────────────────────────
    def _build_preview(self):
        cartao = self._cartao(self.root)
        cartao.grid(row=1, column=1, sticky="nsew", padx=(8, 24), pady=(0, 24))
        cartao.grid_columnconfigure(0, weight=1)
        cartao.grid_rowconfigure(1, weight=1)

        self._rotulo(cartao, "Pré-visualização").grid(
            row=0, column=0, sticky="w", padx=20, pady=(14, 8))

        # Aviso e imagem são labels separados, exibidos um de cada vez.
        area = ctk.CTkFrame(cartao, fg_color=COR["campo"], corner_radius=10)
        area.grid(row=1, column=0, sticky="nsew", padx=20)
        self.lbl_aviso = ctk.CTkLabel(area, text=MSG_VAZIO, font=self._fonte(14),
                                      text_color=COR["texto_suave"])
        self.lbl_imagem = ctk.CTkLabel(area, text="")

        self.lbl_status = self._rotulo(cartao, "", suave=True)
        self.lbl_status.configure(anchor="center")
        self.lbl_status.grid(row=2, column=0, sticky="ew", padx=20, pady=(8, 8))

        self.btn_salvar = ctk.CTkButton(
            cartao, text="Salvar QR Code", command=self._salvar, height=44,
            corner_radius=10, font=self._fonte(15, "bold"),
            fg_color=COR["acento"], hover_color=COR["acento_hover"],
            text_color="#FFFFFF")
        self.btn_salvar.grid(row=3, column=0, sticky="ew", padx=20, pady=(0, 18))

    def _mostrar_aviso(self, texto, cor="texto_suave"):
        self.qr_pil = None
        self.lbl_imagem.place_forget()
        self.lbl_aviso.configure(text=texto, text_color=COR[cor])
        self.lbl_aviso.place(relx=0.5, rely=0.5, anchor="center")
        self.lbl_status.configure(text="")
        self.btn_salvar.configure(state="disabled", fg_color=COR["trilho"])

    def _mostrar_imagem(self, img, tamanho):
        self.lbl_imagem.configure(image=ctk.CTkImage(img, size=tamanho))
        self.lbl_aviso.place_forget()
        self.lbl_imagem.place(relx=0.5, rely=0.5, anchor="center")

    def _mostrar_qr(self):
        self._mostrar_imagem(self.qr_pil, (TAM_PREVIEW, TAM_PREVIEW))
        w, h = self.qr_pil.size
        self.lbl_status.configure(text=f"Imagem final: {w} × {h} px",
                                  text_color=COR["texto_suave"])
        self.btn_salvar.configure(state="normal", fg_color=COR["acento"])

    # ── Tema ───────────────────────────────────────────────────────────────────
    def _mudar_tema(self, nome):
        # Em "system" o CustomTkinter acompanha o sistema com o app aberto
        ctk.set_appearance_mode(MODOS[nome])

    # ── Cores do QR ───────────────────────────────────────────────────────────
    def _escolher_cor_frente(self):
        cor = colorchooser.askcolor(color=self.cor_frente, title="Cor do QR Code")[1]
        if cor:
            self.cor_frente = cor
            self.btn_cor_frente.configure(image=self._amostra(cor))
            self._gerar()

    def _escolher_cor_fundo(self):
        cor = colorchooser.askcolor(color=self.cor_fundo, title="Cor de Fundo")[1]
        if cor:
            self.cor_fundo = cor
            self.btn_cor_fundo.configure(image=self._amostra(cor))
            self._gerar()

    # ── Geração ────────────────────────────────────────────────────────────────
    def _conteudo_atual(self):
        if self.seg_aba.get() == ABA_TEXTO:
            return self.txt_conteudo.get("1.0", "end").strip()
        ssid = self.var_ssid.get().strip()
        if not ssid:
            return ""
        senha  = self.var_senha.get()
        seg    = SEGURANCA[self.seg_seg.get()]
        oculta = "true" if self.var_oculta.get() else "false"

        def esc(s):
            for c in ['\\', ';', ',', '"', ':']:
                s = s.replace(c, '\\' + c)
            return s

        if seg == "nopass":
            return f"WIFI:T:nopass;S:{esc(ssid)};;H:{oculta};;"
        return f"WIFI:T:{seg};S:{esc(ssid)};P:{esc(senha)};H:{oculta};;"

    def _agendar(self, *_):
        """Gera após uma breve pausa, para não travar durante a digitação."""
        if self._tarefa:
            self.root.after_cancel(self._tarefa)
        self._tarefa = self.root.after(ATRASO_MS, self._gerar)

    def _gerar(self):
        if self._tarefa:
            self.root.after_cancel(self._tarefa)
            self._tarefa = None

        if self.seg_aba.get() == ABA_LER:
            return
        conteudo = self._conteudo_atual()
        if not conteudo:
            self._mostrar_aviso(MSG_VAZIO)
            return
        try:
            qr = qrcode.QRCode(
                version=None,
                error_correction=CORRECAO[self.seg_correcao.get()],
                box_size=self.var_tamanho.get(),
                border=self.var_borda.get(),
            )
            qr.add_data(conteudo)
            qr.make(fit=True)
            img = qr.make_image(fill_color=self.cor_frente, back_color=self.cor_fundo)
            self.qr_pil = img.get_image().convert("RGB")
        except (qrcode.exceptions.DataOverflowError, ValueError):
            # qrcode 8.x lança ValueError ("Invalid version") quando não cabe
            self._mostrar_aviso("Conteúdo longo demais para um QR Code.\n"
                                "Reduza o texto ou a correção de erro.", "erro")
            return
        except Exception as e:
            self._mostrar_aviso(f"Não foi possível gerar o QR Code:\n{e}", "erro")
            return
        self._mostrar_qr()

    # ── Salvar ─────────────────────────────────────────────────────────────────
    def _salvar(self):
        self._gerar()  # garante que a última edição entre no arquivo
        if self.qr_pil is None:
            return
        caminho = filedialog.asksaveasfilename(
            defaultextension=".png",
            filetypes=[("PNG", "*.png"), ("JPEG", "*.jpg"), ("Todos", "*.*")],
            title="Salvar QR Code",
            initialfile="qrcode.png"
        )
        if not caminho:
            return
        try:
            self.qr_pil.save(caminho)
        except (OSError, ValueError) as e:
            messagebox.showerror("Erro", f"Não foi possível salvar:\n{e}")
            return
        self.lbl_status.configure(text="✓ QR Code salvo", text_color=COR["sucesso"])


if __name__ == "__main__":
    ctk.set_appearance_mode("system")
    root = ctk.CTk()
    GeradorQRCode(root)
    root.mainloop()
