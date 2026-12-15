import sensor
import time
import ml

sensor.reset()                          # Reset and initialize the sensor.
sensor.set_pixformat(sensor.GRAYSCALE)  # Set pixel format to RGB565 (or GRAYSCALE)
sensor.set_framesize(sensor.QVGA)       # Set frame size to QVGA (320x240)
sensor.set_windowing((240, 240))        # Set 240x240 window.
sensor.skip_frames(time=2000)           # Let the camera adjust.

net = ml.Model("mnist.tflite", load_to_fb=True)

clock = time.clock()
while (True):
    clock.tick()
    img = sensor.snapshot().binary([(0, 64)])
    out = net.predict([img])          # return [ndarray]
    scores = out[0].flatten().tolist()

    conf = max(scores)           # confidence
    number = scores.index(conf)  # predicted result
    img.draw_string((0, 0), "%d" % number, color=255, scale=2)  # show result
    print(number, conf)
    print(clock.fps(), "fps")
