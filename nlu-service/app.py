from flask import Flask, request, jsonify
import threading
import time
import redis
import json

app = Flask(__name__)
redis_client = redis.Redis(host='redis', port=6379, db=0)

def process_nlu_task(message):
    # Simulación de procesamiento de lenguaje natural
    # En un sistema real, aquí iría un modelo de ML
    time.sleep(0.5)  # Simula tiempo de procesamiento
    
    # Análisis simple de intención
    message_lower = message.lower()
    
    if any(word in message_lower for word in ['hola', 'saludos', 'buenos días']):
        intent = 'saludo'
        entities = {'tipo': 'saludo_formal'}
    elif any(word in message_lower for word in ['clima', 'temperatura', 'tiempo']):
        intent = 'clima'
        entities = {'ubicacion': 'local'}
    elif any(word in message_lower for word in ['adios', 'chao', 'hasta luego']):
        intent = 'despedida'
        entities = {}
    else:
        intent = 'desconocido'
        entities = {}
    
    return {
        'intent': intent,
        'entities': entities,
        'confidence': 0.95,
        'original_message': message
    }

@app.route('/process', methods=['POST'])
def process_message():
    data = request.json
    message = data.get('message', '')
    
    # Usar threading para procesamiento paralelo
    result = process_nlu_task(message)
    
    # Publicar en Redis para otros servicios (Pub/Sub)
    redis_client.publish('nlu_results', json.dumps(result))
    
    return jsonify(result)

@app.route('/health', methods=['GET'])
def health():
    return jsonify({'status': 'healthy', 'service': 'nlu-service'})

def process_queued_messages():
    # Worker que procesa mensajes de la cola Redis
    pubsub = redis_client.pubsub()
    pubsub.subscribe('messages_to_nlu')
    
    for message in pubsub.listen():
        if message['type'] == 'message':
            data = json.loads(message['data'])
            result = process_nlu_task(data['message'])
            # Enviar resultado a la cola de respuestas
            redis_client.rpush('nlu_processed', json.dumps(result))

if __name__ == '__main__':
    # Iniciar worker en un hilo separado
    worker_thread = threading.Thread(target=process_queued_messages)
    worker_thread.daemon = True
    worker_thread.start()
    
    app.run(host='0.0.0.0', port=5001, debug=False)