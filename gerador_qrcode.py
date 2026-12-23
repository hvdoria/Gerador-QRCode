import re
import subprocess
from tkinter import filedialog, messagebox, colorchooser

import customtkinter as ctk
import qrcode
from PIL import Image, ImageDraw, ImageTk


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
ATRASO_MS = 120

ABA_TEXTO, ABA_WIFI = "Texto / URL", "WiFi"
CORRECAO = {
    "Baixa": qrcode.constants.ERROR_CORRECT_L,
    "Média": qrcode.constants.ERROR_CORRECT_M,
    "Alta":  qrcode.constants.ERROR_CORRECT_Q,
    "Máx":   qrcode.constants.ERROR_CORRECT_H,
}
SEGURANCA = {"WPA/WPA2": "WPA", "WEP": "WEP", "Sem senha": "nopass"}
MODOS = {"Sistema": "system", "Claro": "light", "Escuro": "dark"}
MSG_VAZIO = "Preencha os dados\npara gerar o QR Code"


class GeradorQRCode:
    def __init__(self, root):
        self.root = root
        self.root.title("Gerador de QR Code")
        self.root.configure(fg_color=COR["fundo"])

        self.qr_pil = None
        self.cor_frente = "#000000"
        self.cor_fundo = "#FFFFFF"
        self._tarefa = None

        self._build_ui()
        self._centralizar(960, 620)
        self._trocar_aba(ABA_TEXTO)
        # O CustomTkinter define o próprio ícone logo após abrir; aplicar depois.
        self.root.after(300, self._definir_icone)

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

        self.seg_aba = self._segmentos(cartao, [ABA_TEXTO, ABA_WIFI],
                                       self._trocar_aba)
        self.seg_aba.grid_columnconfigure((0, 1), uniform="aba")
        self.seg_aba.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 10))

        # As duas abas ocupam a mesma célula: a janela não muda de tamanho.
        self.abas = {ABA_TEXTO: self._build_tab_texto(cartao),
                     ABA_WIFI: self._build_tab_wifi(cartao)}
        for aba in self.abas.values():
            aba.grid(row=1, column=0, sticky="nsew", padx=16, pady=(0, 14))

    def _trocar_aba(self, nome):
        for chave, aba in self.abas.items():
            if chave == nome:
                aba.grid()
            else:
                aba.grid_remove()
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

    # ── Opções compartilhadas ──────────────────────────────────────────────────
    def _build_opcoes(self, pai):
        cartao = self._cartao(pai)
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

    def _mostrar_qr(self):
        img = ctk.CTkImage(self.qr_pil, size=(TAM_PREVIEW, TAM_PREVIEW))
        self.lbl_imagem.configure(image=img)
        self.lbl_aviso.place_forget()
        self.lbl_imagem.place(relx=0.5, rely=0.5, anchor="center")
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
