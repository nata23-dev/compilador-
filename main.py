"""Punto de entrada de la interfaz gráfica del compilador GENESIS."""

from genesis.interfaz import GenesisApp


def main() -> None:
    """Iniciamos la ventana principal del compilador."""
    app = GenesisApp()
    app.mainloop()


if __name__ == "__main__":
    main()
