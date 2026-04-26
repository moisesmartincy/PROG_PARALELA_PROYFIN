from flask import Flask, request, jsonify
import threading
import time
import redis
import json

app = Flask(__name__)
redis_client = redis.Redis(host='redis', port=6379, db=0)

def generate_response(intent_data):
    # Genera respuesta basada en la intención
    intent = intent_data.get('intent', 'desconocido')
    
    responses = {
        'saludo': '¡Hola! ¿Cómo puedo ayudarte hoy?',
        'clima': 'El clima hoy es soleado con 25°C. ¡Un día perfecto!',
        'despedida': '¡Hasta luego! Que tengas un excelente día.',
        'desconocido': 'Lo siento, no entendí tu mensaje. ¿Podrías reformularlo?'
    }
    
    time.sleep(0.3)  # Simula tiempo de procesamiento
    
    return {
        'response': responses.get(intent, responses['desconocido']),
        'intent': intent,
        'timestamp': time.time()
    }

@app.route('/generate', methods=['POST'])
def generate():
    intent_data = request.json
    
    # Procesamiento en paralelo con threading
    import concurrent.futures
    with concurrent.futures.ThreadPoolExecutor() as executor:
        future = executor.submit(generate_response, intent_data)
        result = future.result()
    
    return jsonify(result)

@app.route('/health', methods=['GET'])
def health():
    return jsonify({'status': 'healthy', 'service': 'response-service'})

def response_worker():
    # Worker que escucha resultados de NLU y genera respuestas
    pubsub = redis_client.pubsub()
    pubsub.subscribe('nlu_results')
    
    for message in pubsub.listen():
        if message['type'] == 'message':
            intent_data = json.loads(message['data'])
            response = generate_response(intent_data)
            # Publicar respuesta generada
            redis_client.publish('generated_responses', json.dumps(response))

if __name__ == '__main__':
    # Iniciar múltiples workers para procesamiento paralelo
    for i in range(3):  # 3 workers en paralelo
        worker_thread = threading.Thread(target=response_worker)
        worker_thread.daemon = True
        worker_thread.start()
        time.sleep(0.1)  # Pequeño delay entre workers
    
    app.run(host='0.0.0.0', port=5002, debug=False)