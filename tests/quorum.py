import argparse

import pika

parser = argparse.ArgumentParser()
parser.add_argument("operation", choices=["publish", "consume"])
parser.add_argument("queue")
args = parser.parse_args()
if not args.queue.startswith("hackathon-ha-check-"):
    parser.error("Use a unique hackathon-ha-check- queue for this test")

with pika.BlockingConnection(pika.ConnectionParameters(host="127.0.0.1")) as connection:
    channel = connection.channel()
    if args.operation == "publish":
        channel.queue_declare(
            queue=args.queue,
            durable=True,
            arguments={"x-queue-type": "quorum", "x-quorum-initial-group-size": 3},
        )
        channel.confirm_delivery()
        channel.basic_publish(
            "", args.queue, args.queue.encode(),
            properties=pika.BasicProperties(delivery_mode=2), mandatory=True,
        )
        print("Message confirmed")
    else:
        channel.queue_declare(queue=args.queue, passive=True)
        delivery, _, body = channel.basic_get(args.queue, auto_ack=False)
        if delivery is None or body != args.queue.encode():
            raise RuntimeError("Confirmed message missing")
        channel.basic_ack(delivery.delivery_tag)
        remaining = channel.queue_declare(queue=args.queue, passive=True).method.message_count
        if remaining:
            raise RuntimeError("Unexpected messages remain in the test queue")
        channel.queue_delete(queue=args.queue)
        print("Confirmed message consumed and acknowledged")
