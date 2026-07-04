import json
import services.processor as processor


if __name__ == "__main__":
    result = processor.process_pending()
    if result is not None:
        print(result)

