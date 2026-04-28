from waitress import serve
from comitas.wsgi import application

if __name__ == '__main__':
    print("Comitas e-Health démarré sur http://192.168.1.147")
    serve(
        application,
        host='127.0.0.1',
        port=8000,
        threads=8,
    )
