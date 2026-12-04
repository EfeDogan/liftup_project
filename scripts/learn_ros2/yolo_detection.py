from ultralytics import YOLO
import cv2

model = YOLO("/workspace/runtime/yolo-ilk-deneme/yolov8m.pt")
#print(model.names)
result = model.predict("/workspace/runtime/yolo-ilk-deneme/kamera2.png",
                       imgsz=960, conf=0.25, classes=[2], device="cpu")[0]

annotated_frame = result.plot()

cv2.imshow("Detected Cars", annotated_frame)
cv2.waitKey(0)
cv2.destroyAllWindows()