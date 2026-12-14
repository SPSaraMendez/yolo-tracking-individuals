from pathlib import Path
from ultralytics import YOLO

# Ruta al archivo YAML de Roboflow
DATA_YAML = Path("IA PROYECTO --.v12i.yolo26") / "data.yaml"

# Modelo base para entrenar (descarga automática si no está local)
PRETRAINED = "yolov8n.pt"

# Configuración de entrenamiento
EPOCHS = 15
BATCH_SIZE = 16
IMAGE_SIZE = 640
PROJECT = "runs/train"
NAME = "roboflow_persons"

if __name__ == "__main__":
    print(f"Entrenando con dataset: {DATA_YAML}")
    print(f"Modelo base: {PRETRAINED}")

    model = YOLO(PRETRAINED)
    model.train(
        data=str(DATA_YAML),
        epochs=EPOCHS,
        imgsz=IMAGE_SIZE,
        batch=BATCH_SIZE,
        project=PROJECT,
        name=NAME,
        save=True,
        resume=True,
    )

    print("Entrenamiento completado. Revisa runs/train/roboflow_persons para los resultados.")
