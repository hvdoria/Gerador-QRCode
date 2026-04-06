import tkinter as tk
from tkinter import ttk, filedialog, messagebox, colorchooser
import qrcode
from PIL import Image, ImageTk
import subprocess
import re


# ── Temas ─────────────────────────────────────────────────────────────────────
TEMAS = {
    "light": {
        "bg":          "#F5F5F5",
        "bg_alt":      "#EBEBEB",
        "bg_right":    "#E2E2E2",
        "bg_input":    "#FFFFFF",
        "fg":          "#1A1A2E",
        "fg_label":    "#333333",
        "fg_hint":     "#888888",
        "fg_preview":  "#AAAAAA",
        "accent":      "#4A90D9",
        "accent_dark": "#357ABD",
        "tab_sel_bg":  "#4A90D9",
        "tab_sel_fg":  "#FFFFFF",
        "tab_bg":      "#D5D5D5",
        "tab_fg":      "#555555",
        "btn_wifi_bg": "#27AE60",
        "btn_wifi_ab": "#1E8449",
        "scale_trough":"#D0D0D0",
        "radio_sel":   "#4A90D9",
        "border":      "#CCCCCC",
        "icon_moon":   "🌙  Modo Escuro",
        "preview_bg":  "#E2E2E2",
    },
    "dark": {
        "bg":          "#1E1E1E",
        "bg_alt":      "#252526",
        "bg_right":    "#181818",
        "bg_input":    "#2D2D2D",
        "fg":          "#E8E8E8",
        "fg_label":    "#C8C8C8",
        "fg_hint":     "#666666",
        "fg_preview":  "#555555",
        "accent":      "#4A9EE8",
        "accent_dark": "#3178C6",
        "tab_sel_bg":  "#4A9EE8",
        "tab_sel_fg":  "#FFFFFF",
        "tab_bg":      "#2D2D2D",
        "tab_fg":      "#9D9D9D",
        "btn_wifi_bg": "#1A7A42",
        "btn_wifi_ab": "#145C31",
        "scale_trough":"#3C3C3C",
        "radio_sel":   "#4A9EE8",
        "border":      "#3C3C3C",
        "icon_moon":   "☀️  Modo Claro",
        "preview_bg":  "#181818",
    },
}


class GeradorQRCode:
    def __init__(self, root):
        self.root = root
        self.root.title("Gerador de QR Code")
        self.root.resizable(False, False)

        self._modo = "light"
        self.qr_pil   = None
        self.qr_image = None
        self.cor_frente = "#000000"
        self.cor_fundo  = "#FFFFFF"

        # Registros de widgets para retemagem
        self._w_bg        = []   # fundo principal
        self._w_bg_alt    = []   # fundo alternativo (frames internos)
        self._w_bg_right  = []   # painel direito
        self._w_bg_input  = []   # inputs
        self._w_fg        = []   # texto principal
        self._w_fg_label  = []   # labels
        self._w_fg_hint   = []   # dica
        self._w_scale     = []   # sliders
        self._w_radio     = []   # radiobuttons
        self._w_check     = []   # checkbuttons
        self._w_tabs      = []   # frames das abas

        self._build_ui()
        self._centralizar(980, 620)
        self._aplicar_tema()

    # ── Centralizar ────────────────────────────────────────────────────────────
    def _centralizar(self, w, h):
        self.root.update_idletasks()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        self.root.geometry(f"{w}x{h}+{(sw-w)//2}+{(sh-h)//2}")

    @property
    def T(self):
        return TEMAS[self._modo]

    # ── Build UI ───────────────────────────────────────────────────────────────
    def _build_ui(self):
        # ── Painel esquerdo
        self.frame_left = tk.Frame(self.root, width=480, padx=20, pady=16)
        self.frame_left.pack(side="left", fill="y")
        self.frame_left.pack_propagate(False)
        self._w_bg.append(self.frame_left)

        # Cabeçalho: título + toggle de tema
        header = tk.Frame(self.frame_left)
        header.pack(fill="x", pady=(0, 14))
        self._w_bg.append(header)

        self.lbl_titulo = tk.Label(header, text="Gerador de QR Code",
                                   font=("Segoe UI", 15, "bold"))
        self.lbl_titulo.pack(side="left")
        self._w_fg.append(self.lbl_titulo)
        self._w_bg.append(self.lbl_titulo)

        self.btn_tema = tk.Button(header, command=self._toggle_tema,
                                  font=("Segoe UI", 9), relief="flat",
                                  padx=10, pady=4, cursor="hand2", bd=0)
        self.btn_tema.pack(side="right", padx=(0, 2))
        self._w_bg_alt.append(self.btn_tema)
        self._w_fg_label.append(self.btn_tema)

        # Notebook (abas) — usa tema "clam" para foreground funcionar
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("App.TNotebook", borderwidth=0, tabmargins=0)
        style.configure("App.TNotebook.Tab", font=("Segoe UI", 10),
                        padding=[14, 6], borderwidth=0)

        self.notebook = ttk.Notebook(self.frame_left, style="App.TNotebook")
        self.notebook.pack(fill="x")
        self.notebook.bind("<<NotebookTabChanged>>", lambda e: self._gerar())

        self._build_tab_texto()
        self._build_tab_wifi()
        self._build_opcoes()

        # Botão salvar
        self.btn_salvar = tk.Button(self.frame_left, text="Salvar QR Code como PNG",
                                    command=self._salvar,
                                    font=("Segoe UI", 11, "bold"),
                                    relief="flat", padx=10, pady=9,
                                    cursor="hand2", fg="white")
        self.btn_salvar.pack(fill="x", pady=(14, 0))

        # ── Painel direito
        self.frame_right = tk.Frame(self.root, padx=20, pady=20)
        self.frame_right.pack(side="right", fill="both", expand=True)
        self._w_bg_right.append(self.frame_right)

        self.lbl_preview_title = tk.Label(self.frame_right, text="Preview",
                                          font=("Segoe UI", 11, "bold"))
        self.lbl_preview_title.pack(anchor="n", pady=(0, 10))
        self._w_bg_right.append(self.lbl_preview_title)
        self._w_fg_label.append(self.lbl_preview_title)

        self.lbl_preview = tk.Label(self.frame_right,
                                    text="Preencha os dados\npara gerar o QR Code",
                                    font=("Segoe UI", 12))
        self.lbl_preview.pack(expand=True)
        self._w_bg_right.append(self.lbl_preview)

    # ── Aba Texto ──────────────────────────────────────────────────────────────
    def _build_tab_texto(self):
        self.tab_texto = tk.Frame(self.notebook, pady=12, padx=2)
        self.notebook.add(self.tab_texto, text="  Texto / URL  ")
        self._w_tabs.append(self.tab_texto)
        self._w_bg.append(self.tab_texto)

        lbl = tk.Label(self.tab_texto, text="Conteúdo",
                       font=("Segoe UI", 10, "bold"))
        lbl.pack(anchor="w")
        self._w_bg.append(lbl)
        self._w_fg_label.append(lbl)

        self.txt_conteudo = tk.Text(self.tab_texto, height=7,
                                    font=("Segoe UI", 10), wrap="word",
                                    bd=0, relief="flat",
                                    highlightthickness=1)
        self.txt_conteudo.pack(fill="x", pady=(4, 0))
        self.txt_conteudo.bind("<KeyRelease>", lambda e: self._gerar())
        self._w_bg_input.append(self.txt_conteudo)

        lbl_dica = tk.Label(self.tab_texto,
                            text="Cole URLs, textos, e-mails, telefones…",
                            font=("Segoe UI", 8))
        lbl_dica.pack(anchor="w", pady=(5, 0))
        self._w_bg.append(lbl_dica)
        self._w_fg_hint.append(lbl_dica)

    # ── Aba WiFi ───────────────────────────────────────────────────────────────
    def _build_tab_wifi(self):
        self.tab_wifi = tk.Frame(self.notebook, pady=12, padx=2)
        self.notebook.add(self.tab_wifi, text="  WiFi  ")
        self._w_tabs.append(self.tab_wifi)
        self._w_bg.append(self.tab_wifi)

        self.btn_detectar = tk.Button(self.tab_wifi,
                                      text="  Detectar rede WiFi atual",
                                      command=self._detectar_wifi,
                                      font=("Segoe UI", 9, "bold"),
                                      relief="flat", padx=8, pady=6,
                                      cursor="hand2", fg="white", anchor="w")
        self.btn_detectar.pack(fill="x", pady=(0, 14))

        # SSID
        lbl_ssid = tk.Label(self.tab_wifi, text="Nome da rede (SSID)",
                            font=("Segoe UI", 10, "bold"))
        lbl_ssid.pack(anchor="w")
        self._w_bg.append(lbl_ssid)
        self._w_fg_label.append(lbl_ssid)

        self.var_ssid = tk.StringVar()
        self.var_ssid.trace_add("write", lambda *_: self._gerar())
        self.entry_ssid = tk.Entry(self.tab_wifi, textvariable=self.var_ssid,
                                   font=("Segoe UI", 10), bd=0, relief="flat",
                                   highlightthickness=1)
        self.entry_ssid.pack(fill="x", pady=(4, 12))
        self._w_bg_input.append(self.entry_ssid)

        # Senha
        lbl_pw = tk.Label(self.tab_wifi, text="Senha",
                          font=("Segoe UI", 10, "bold"))
        lbl_pw.pack(anchor="w")
        self._w_bg.append(lbl_pw)
        self._w_fg_label.append(lbl_pw)

        frame_pw = tk.Frame(self.tab_wifi)
        frame_pw.pack(fill="x", pady=(4, 12))
        self._w_bg.append(frame_pw)

        self.var_senha = tk.StringVar()
        self.var_senha.trace_add("write", lambda *_: self._gerar())
        self.entry_senha = tk.Entry(frame_pw, textvariable=self.var_senha,
                                    font=("Segoe UI", 10), show="●",
                                    bd=0, relief="flat", highlightthickness=1)
        self.entry_senha.pack(side="left", fill="x", expand=True)
        self._w_bg_input.append(self.entry_senha)

        self.var_mostrar = tk.BooleanVar(value=False)
        self.chk_mostrar = tk.Checkbutton(frame_pw, text=" Mostrar",
                                          variable=self.var_mostrar,
                                          command=self._toggle_senha,
                                          font=("Segoe UI", 9))
        self.chk_mostrar.pack(side="left", padx=(8, 0))
        self._w_bg.append(self.chk_mostrar)
        self._w_fg_label.append(self.chk_mostrar)
        self._w_check.append(self.chk_mostrar)

        # Segurança
        lbl_seg = tk.Label(self.tab_wifi, text="Segurança",
                           font=("Segoe UI", 10, "bold"))
        lbl_seg.pack(anchor="w")
        self._w_bg.append(lbl_seg)
        self._w_fg_label.append(lbl_seg)

        self.var_seg = tk.StringVar(value="WPA")
        frame_seg = tk.Frame(self.tab_wifi)
        frame_seg.pack(fill="x", pady=(4, 10))
        self._w_bg.append(frame_seg)

        for texto, val in [("WPA/WPA2", "WPA"), ("WEP", "WEP"), ("Sem senha", "nopass")]:
            rb = tk.Radiobutton(frame_seg, text=texto, variable=self.var_seg,
                                value=val, command=self._gerar,
                                font=("Segoe UI", 9))
            rb.pack(side="left", padx=(0, 12))
            self._w_bg.append(rb)
            self._w_fg_label.append(rb)
            self._w_radio.append(rb)

        # Rede oculta
        self.var_oculta = tk.BooleanVar(value=False)
        self.chk_oculta = tk.Checkbutton(self.tab_wifi, text="Rede oculta (hidden)",
                                         variable=self.var_oculta,
                                         command=self._gerar,
                                         font=("Segoe UI", 9))
        self.chk_oculta.pack(anchor="w")
        self._w_bg.append(self.chk_oculta)
        self._w_fg_label.append(self.chk_oculta)
        self._w_check.append(self.chk_oculta)

    def _toggle_senha(self):
        self.entry_senha.config(show="" if self.var_mostrar.get() else "●")

    def _detectar_wifi(self):
        try:
            r = subprocess.run(["netsh", "wlan", "show", "interfaces"],
                               capture_output=True, text=True, encoding="cp850")
            m = re.search(r"SSID\s*:\s(.+)", r.stdout)
            if not m:
                messagebox.showwarning("WiFi", "Nenhuma rede WiFi conectada encontrada.")
                return
            ssid = m.group(1).strip()
            self.var_ssid.set(ssid)

            r2 = subprocess.run(
                ["netsh", "wlan", "show", "profile", f"name={ssid}", "key=clear"],
                capture_output=True, text=True, encoding="cp850")
            sm = re.search(r"Conte[uú]do da chave\s*:\s(.+)", r2.stdout) or \
                 re.search(r"Key Content\s*:\s(.+)", r2.stdout)
            if sm:
                self.var_senha.set(sm.group(1).strip())
            else:
                self.var_senha.set("")
                messagebox.showinfo("WiFi",
                    f"Rede '{ssid}' detectada.\n"
                    "Senha não lida automaticamente — insira manualmente.")
            self._gerar()
        except Exception as e:
            messagebox.showerror("Erro", f"Não foi possível detectar o WiFi:\n{e}")

    # ── Opções compartilhadas ──────────────────────────────────────────────────
    def _build_opcoes(self):
        sep = tk.Frame(self.frame_left, height=1)
        sep.pack(fill="x", pady=(12, 10))
        self._w_bg_alt.append(sep)

        frame = tk.Frame(self.frame_left)
        frame.pack(fill="x")
        self._w_bg.append(frame)

        # Correção de erro
        lbl_corr = tk.Label(frame, text="Correção de Erro",
                            font=("Segoe UI", 9, "bold"))
        lbl_corr.grid(row=0, column=0, sticky="w", pady=(0, 2))
        self._w_bg.append(lbl_corr)
        self._w_fg_label.append(lbl_corr)

        self.var_correcao = tk.StringVar(value="M")
        f_corr = tk.Frame(frame)
        f_corr.grid(row=1, column=0, sticky="w", pady=(0, 8))
        self._w_bg.append(f_corr)
        for nivel, desc in [("L", "Baixa"), ("M", "Média"), ("Q", "Alta"), ("H", "Máx")]:
            rb = tk.Radiobutton(f_corr, text=desc, variable=self.var_correcao,
                                value=nivel, command=self._gerar,
                                font=("Segoe UI", 9))
            rb.pack(side="left", padx=(0, 6))
            self._w_bg.append(rb)
            self._w_fg_label.append(rb)
            self._w_radio.append(rb)

        # Tamanho
        lbl_tam = tk.Label(frame, text="Tamanho do módulo",
                           font=("Segoe UI", 9, "bold"))
        lbl_tam.grid(row=0, column=1, sticky="w", padx=(20, 0))
        self._w_bg.append(lbl_tam)
        self._w_fg_label.append(lbl_tam)

        self.var_tamanho = tk.IntVar(value=10)
        sc_tam = tk.Scale(frame, from_=5, to=20, orient="horizontal",
                          variable=self.var_tamanho,
                          command=lambda e: self._gerar(),
                          highlightthickness=0, length=140, bd=0)
        sc_tam.grid(row=1, column=1, sticky="w", padx=(20, 0), pady=(0, 8))
        self._w_bg.append(sc_tam)
        self._w_fg_label.append(sc_tam)
        self._w_scale.append(sc_tam)

        # Borda
        lbl_borda = tk.Label(frame, text="Borda",
                             font=("Segoe UI", 9, "bold"))
        lbl_borda.grid(row=0, column=2, sticky="w", padx=(12, 0))
        self._w_bg.append(lbl_borda)
        self._w_fg_label.append(lbl_borda)

        self.var_borda = tk.IntVar(value=4)
        sc_borda = tk.Scale(frame, from_=0, to=10, orient="horizontal",
                            variable=self.var_borda,
                            command=lambda e: self._gerar(),
                            highlightthickness=0, length=80, bd=0)
        sc_borda.grid(row=1, column=2, sticky="w", padx=(12, 0), pady=(0, 8))
        self._w_bg.append(sc_borda)
        self._w_fg_label.append(sc_borda)
        self._w_scale.append(sc_borda)

        # Cores
        lbl_cores = tk.Label(frame, text="Cores do QR Code",
                             font=("Segoe UI", 9, "bold"))
        lbl_cores.grid(row=2, column=0, sticky="w", pady=(0, 4))
        self._w_bg.append(lbl_cores)
        self._w_fg_label.append(lbl_cores)

        f_cor = tk.Frame(frame)
        f_cor.grid(row=3, column=0, columnspan=3, sticky="w")
        self._w_bg.append(f_cor)

        self.btn_cor_frente = tk.Button(f_cor, text="  Cor do QR  ",
                                        command=self._escolher_cor_frente,
                                        bg=self.cor_frente, fg="white",
                                        font=("Segoe UI", 9), relief="flat",
                                        padx=8, pady=4, cursor="hand2")
        self.btn_cor_frente.pack(side="left", padx=(0, 10))

        self.btn_cor_fundo = tk.Button(f_cor, text="  Cor de Fundo  ",
                                       command=self._escolher_cor_fundo,
                                       bg=self.cor_fundo, fg="#333",
                                       font=("Segoe UI", 9), relief="flat",
                                       padx=8, pady=4, cursor="hand2")
        self.btn_cor_fundo.pack(side="left")

    # ── Tema ───────────────────────────────────────────────────────────────────
    def _toggle_tema(self):
        self._modo = "dark" if self._modo == "light" else "light"
        self._aplicar_tema()

    def _aplicar_tema(self):
        t = self.T

        self.root.configure(bg=t["bg"])

        for w in self._w_bg:
            w.configure(bg=t["bg"])
        for w in self._w_bg_alt:
            w.configure(bg=t["bg_alt"])
        for w in self._w_bg_right:
            w.configure(bg=t["bg_right"])
        for w in self._w_fg:
            w.configure(fg=t["fg"], bg=t["bg"])
        for w in self._w_fg_label:
            w.configure(fg=t["fg_label"])
        for w in self._w_fg_hint:
            w.configure(fg=t["fg_hint"])

        # Inputs
        for w in self._w_bg_input:
            w.configure(bg=t["bg_input"], fg=t["fg_label"],
                        insertbackground=t["fg_label"],
                        highlightcolor=t["accent"],
                        highlightbackground=t["border"])

        # Sliders
        for w in self._w_scale:
            w.configure(bg=t["bg"], fg=t["fg_label"],
                        troughcolor=t["scale_trough"],
                        activebackground=t["accent"])

        # Radio e Checkbuttons
        for w in self._w_radio + self._w_check:
            w.configure(bg=t["bg"], fg=t["fg_label"],
                        activebackground=t["bg"],
                        activeforeground=t["accent"],
                        selectcolor=t["bg_input"])

        # Botão tema
        self.btn_tema.configure(text=t["icon_moon"],
                                bg=t["bg_alt"], fg=t["fg_label"],
                                activebackground=t["bg_alt"],
                                activeforeground=t["accent"])

        # Botão salvar
        self.btn_salvar.configure(bg=t["accent"],
                                  activebackground=t["accent_dark"])

        # Botão WiFi
        self.btn_detectar.configure(bg=t["btn_wifi_bg"],
                                    activebackground=t["btn_wifi_ab"])

        # Preview
        self.lbl_preview.configure(bg=t["bg_right"], fg=t["fg_preview"])
        self.lbl_preview_title.configure(bg=t["bg_right"], fg=t["fg_label"])
        self.frame_right.configure(bg=t["bg_right"])

        # Separador
        for w in self._w_bg_alt:
            w.configure(bg=t["bg_alt"])

        # Notebook (abas)
        style = ttk.Style()
        style.configure("App.TNotebook", background=t["bg"], borderwidth=0)
        style.configure("App.TNotebook.Tab",
                        background=t["tab_bg"],
                        foreground=t["tab_fg"],
                        font=("Segoe UI", 10),
                        padding=[14, 6])
        style.map("App.TNotebook.Tab",
                  background=[("selected", t["tab_sel_bg"]),
                               ("active",   t["accent"]),
                               ("!selected", t["tab_bg"])],
                  foreground=[("selected", t["tab_sel_fg"]),
                               ("active",   "#FFFFFF"),
                               ("!selected", t["tab_fg"])])

        # Frames das abas
        for w in self._w_tabs:
            w.configure(bg=t["bg"])

    # ── Cores do QR ───────────────────────────────────────────────────────────
    def _escolher_cor_frente(self):
        cor = colorchooser.askcolor(color=self.cor_frente, title="Cor do QR Code")[1]
        if cor:
            self.cor_frente = cor
            self.btn_cor_frente.configure(bg=cor)
            self._gerar()

    def _escolher_cor_fundo(self):
        cor = colorchooser.askcolor(color=self.cor_fundo, title="Cor de Fundo")[1]
        if cor:
            self.cor_fundo = cor
            self.btn_cor_fundo.configure(bg=cor)
            self._gerar()

    # ── Geração ────────────────────────────────────────────────────────────────
    def _conteudo_atual(self):
        tab = self.notebook.index("current")
        if tab == 0:
            return self.txt_conteudo.get("1.0", "end").strip()
        ssid = self.var_ssid.get().strip()
        if not ssid:
            return ""
        senha  = self.var_senha.get()
        seg    = self.var_seg.get()
        oculta = "true" if self.var_oculta.get() else "false"

        def esc(s):
            for c in ['\\', ';', ',', '"', ':']:
                s = s.replace(c, '\\' + c)
            return s

        if seg == "nopass":
            return f"WIFI:T:nopass;S:{esc(ssid)};;H:{oculta};;"
        return f"WIFI:T:{seg};S:{esc(ssid)};P:{esc(senha)};H:{oculta};;"

    def _gerar(self, *_):
        conteudo = self._conteudo_atual()
        if not conteudo:
            self.lbl_preview.config(image="",
                text="Preencha os dados\npara gerar o QR Code",
                font=("Segoe UI", 12))
            self.qr_pil = None
            return

        niveis = {"L": qrcode.constants.ERROR_CORRECT_L,
                  "M": qrcode.constants.ERROR_CORRECT_M,
                  "Q": qrcode.constants.ERROR_CORRECT_Q,
                  "H": qrcode.constants.ERROR_CORRECT_H}
        try:
            qr = qrcode.QRCode(
                version=None,
                error_correction=niveis[self.var_correcao.get()],
                box_size=self.var_tamanho.get(),
                border=self.var_borda.get(),
            )
            qr.add_data(conteudo)
            qr.make(fit=True)

            img = qr.make_image(fill_color=self.cor_frente, back_color=self.cor_fundo)
            self.qr_pil = img.get_image()

            preview = self.qr_pil.copy()
            preview.thumbnail((380, 380), Image.LANCZOS)
            self.qr_image = ImageTk.PhotoImage(preview)
            self.lbl_preview.config(image=self.qr_image, text="")
        except Exception as e:
            messagebox.showerror("Erro", f"Não foi possível gerar o QR Code:\n{e}")

    # ── Salvar ─────────────────────────────────────────────────────────────────
    def _salvar(self):
        if self.qr_pil is None:
            messagebox.showwarning("Aviso", "Gere um QR Code antes de salvar.")
            return
        caminho = filedialog.asksaveasfilename(
            defaultextension=".png",
            filetypes=[("PNG", "*.png"), ("JPEG", "*.jpg"), ("Todos", "*.*")],
            title="Salvar QR Code",
            initialfile="qrcode.png"
        )
        if caminho:
            self.qr_pil.save(caminho)
            messagebox.showinfo("Salvo!", f"QR Code salvo em:\n{caminho}")


if __name__ == "__main__":
    root = tk.Tk()
    GeradorQRCode(root)
    root.mainloop()
