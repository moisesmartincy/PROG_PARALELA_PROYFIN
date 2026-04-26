from flask import Flask, request, jsonify
import requests
import redis
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor

app = Flask(__name__)
redis_client = redis.Redis(host='redis', port=6379, db=0)

# URLs de los servicios (definidas en docker-compose)
NLU_SERVICE_URL = "http://nlu-service:5001"
RESPONSE_SERVICE_URL = "http://response-service:5002"
LOGGING_SERVICE_URL = "http://logging-service:5003"

def call_service_async(url, endpoint, data):
    # Llama a un servicio de forma asíncrona
    try:
        response = requests.post(
            f"{url}/{endpoint}",
            json=data,
            timeout=5
        )
        return response.json()
    except Exception as e:
        return {'error': str(e)}

@app.route('/chat', methods=['POST'])
def chat():
    data = request.json
    message = data.get('message', '')
    
    if not message:
        return jsonify({'error': 'No message provided'}), 400
    
    # Registrar inicio de la conversación
    requests.post(
        f"{LOGGING_SERVICE_URL}/log",
        json={
            'message': f"Mensaje recibido: {message}",
            'service': 'gateway',
            'level': 'INFO'
        }
    )
    
    try:
        # Usar ThreadPoolExecutor para llamadas paralelas a servicios
        with ThreadPoolExecutor(max_workers=3) as executor:
            # Procesar NLU
            nlu_future = executor.submit(
                call_service_async,
                NLU_SERVICE_URL,
                'process',
                {'message': message}
            )
            
            # Esperar resultado de NLU
            nlu_result = nlu_future.result(timeout=3)
            
            if 'error' in nlu_result:
                raise Exception(f"NLU error: {nlu_result['error']}")
            
            # Generar respuesta basada en NLU
            response_future = executor.submit(
                call_service_async,
                RESPONSE_SERVICE_URL,
                'generate',
                nlu_result
            )
            
            response_result = response_future.result(timeout=3)
            
            # Loggear el resultado
            log_future = executor.submit(
                call_service_async,
                LOGGING_SERVICE_URL,
                'log',
                {
                    'message': f"Respuesta generada para: {message}",
                    'service': 'gateway',
                    'level': 'INFO'
                }
            )
            
            # También publicar en Redis para procesamiento asíncrono
            redis_client.publish('chat_completions', json.dumps({
                'message': message,
                'response': response_result,
                'timestamp': time.time()
            }))
            
            return jsonify(response_result)
            
    except Exception as e:
        # Loggear error
        requests.post(
            f"{LOGGING_SERVICE_URL}/log",
            json={
                'message': f"Error: {str(e)}",
                'service': 'gateway',
                'level': 'ERROR'
            }
        )
        
        return jsonify({
            'error': 'Service unavailable',
            'response': 'Lo siento, estoy teniendo problemas técnicos. Por favor, intenta de nuevo.'
        }), 500

@app.route('/health', methods=['GET'])
def health():
    # Verificar salud de todos los servicios
    services = {
        'nlu-service': NLU_SERVICE_URL,
        'response-service': RESPONSE_SERVICE_URL,
        'logging-service': LOGGING_SERVICE_URL
    }
    
    status = {}
    for name, url in services.items():
        try:
            response = requests.get(f"{url}/health", timeout=2)
            status[name] = response.json()
        except:
            status[name] = {'status': 'unreachable'}
    
    return jsonify({
        'gateway': 'healthy',
        'services': status
    })

@app.route('/stats', methods=['GET'])
def stats():
    # Obtener estadísticas del sistema
    try:
        logs_response = requests.get(f"{LOGGING_SERVICE_URL}/logs?limit=100")
        logs_data = logs_response.json()
        
        return jsonify({
            'total_logs': logs_data.get('count', 0),
            'system_status': 'operational'
        })
    except:
        return jsonify({'error': 'Cannot retrieve stats'}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)