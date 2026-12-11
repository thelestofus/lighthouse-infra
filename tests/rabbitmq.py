import uuid

import pika

queue = "hackathon-smoke-" + uuid.uuid4().hex
payload = uuid.uuid4().bytes
connection = pika.BlockingConnection()
try:
    publisher = connection.channel()
    publisher.queue_declare(queue=queue, durable=True, arguments={"x-expires": 60000})
    publisher.confirm_delivery()
    publisher.basic_publish("", queue, payload, mandatory=True)
    consumer = connection.channel()
    delivery, _, body = consumer.basic_get(queue, auto_ack=False)
    if delivery is None or body != payload:
        raise RuntimeError("Initial delivery failed")
    consumer.close()
    delivery, _, body = publisher.basic_get(queue, auto_ack=False)
    if delivery is None or not delivery.redelivered or body != payload:
        raise RuntimeError("Missing redelivery after consumer disconnect")
    publisher.basic_ack(delivery.delivery_tag)
    publisher.queue_delete(queue=queue)
    print("Publish, redelivery and ACK passed")
finally:
    if connection.is_open:
        connection.close()
