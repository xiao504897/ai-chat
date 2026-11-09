from fastapi import FastAPI

app = FastAPI(title='AI chat API', version='0.1.0')

@app.get('/')
def root():
    return {
        'message': 'AI chat API is running',
    }

@app.get('/echo/{item_id}')
def echo(item_id: int, q: str = 'default'):
    return {
        'item_id': item_id,
        'q': q,
        'item_type': type(item_id).__name__
    }