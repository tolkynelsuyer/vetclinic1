import click
from werkzeug.security import generate_password_hash

from .database import connection, seed, users


def init_app(app):
    @app.cli.command("init-db")
    @click.option("--demo", is_flag=True, help="Добавить демонстрационные данные.")
    @click.option("--reset", is_flag=True, help="УДАЛИТЬ все таблицы и создать заново.")
    def init_db(demo, reset):
        """Создать таблицы базы данных."""
        if reset:
            click.confirm("Все данные VetClinic будут удалены. Продолжить?", abort=True)
        connection.create_schema(reset=reset)
        click.echo("Таблицы готовы.")
        if demo:
            if seed.seed_demo():
                click.echo("Демо-данные добавлены. Аккаунты перечислены в README.md.")
            else:
                click.echo("В базе уже есть пользователи — демо-данные пропущены.")

    @app.cli.command("create-admin")
    @click.option("--email", prompt="Email")
    @click.option("--name", prompt="Имя")
    @click.password_option(prompt="Пароль", confirmation_prompt="Повторите пароль")
    def create_admin(email, name, password):
        """Создать администратора."""
        if len(password) < 8:
            raise click.ClickException("Пароль должен быть не короче 8 символов.")
        if users.get_by_email(email):
            raise click.ClickException("Такой email уже занят.")
        users.create(email, generate_password_hash(password), name, "", "admin")
        click.echo("Администратор создан.")
