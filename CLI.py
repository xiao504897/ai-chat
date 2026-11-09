from chat_service import ChatService
import typer

app = typer.Typer(help='AI chat main')
service = ChatService()

@app.command()
def chat(
    session: str = typer.Option('default', help='session_id'),
    stream: bool = typer.Option(True, help='if stream output')
):
    # turn on talk
    typer.echo(f'会话[{session}].输入exit退出', color='green')
    while True:
        try:
            user_input = typer.prompt('user\n')
            if user_input.lower() == 'exit':
                break
            print('AI:\n', end='', flush=True)

            # 调用LLM
            result = service.chat(session, user_input, stream=stream)
            if stream:
                for chunk in result:
                    print(chunk, end='', flush=True)
                print()

            else:
                content, usage = result
                print(content)
                print(f'[token usage:{usage.total_tokens if usage else 0:}]')


        except (KeyboardInterrupt, EOFError):
            typer.echo('\n bye')
            break



if __name__ == '__main__':
    app()