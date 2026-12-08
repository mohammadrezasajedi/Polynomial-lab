"""Development entry point for the Polynomial Analyzer web application."""

from app.ui.web import create_app


app = create_app()


if __name__ == "__main__":
    app.run(debug=True)
