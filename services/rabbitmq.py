import time
import json
import threading
import pika
from loguru import logger
from config import config


class RabbitMQService:
    def __init__(self):
        self.connection = None
        self.channel = None
        self.is_connected = False
        self._lock = threading.Lock()

    def _get_connection_params(self):
        credentials = pika.PlainCredentials(
            config.RABBITMQ_USERNAME, config.RABBITMQ_PASSWORD
        )
        return pika.ConnectionParameters(
            host=config.RABBITMQ_HOST,
            port=config.RABBITMQ_PORT,
            virtual_host=config.RABBITMQ_VHOST,
            credentials=credentials,
            heartbeat=60,
            blocked_connection_timeout=300,
            connection_attempts=3,
            retry_delay=2,
        )

    def connect(self):
        with self._lock:
            if self.is_connected:
                return

            retries = 0
            max_retries = 10
            while retries < max_retries:
                try:
                    logger.info("Connecting to RabbitMQ...")
                    params = self._get_connection_params()
                    self.connection = pika.BlockingConnection(params)
                    self.channel = self.connection.channel()

                    # detection.yolo is a pre-existing server-managed queue.
                    # Use passive=True — only verify it exists, do NOT redeclare
                    # with different arguments (would cause PRECONDITION_FAILED).
                    self.channel.queue_declare(
                        queue=config.RABBITMQ_QUEUE_CONSUME,
                        passive=True,
                    )
                    logger.info(f"Queue verified: {config.RABBITMQ_QUEUE_CONSUME}")

                    self.channel.basic_qos(prefetch_count=config.RABBITMQ_PREFETCH)

                    self.is_connected = True
                    logger.info(
                        f"RabbitMQ connected. Listening on: {config.RABBITMQ_QUEUE_CONSUME}"
                    )
                    return
                except Exception as e:
                    retries += 1
                    logger.error(
                        f"RabbitMQ connection failed (attempt {retries}/{max_retries}): {e}"
                    )
                    if retries < max_retries:
                        time.sleep(config.RABBITMQ_RECONNECT_DELAY)

            raise RuntimeError("Failed to connect to RabbitMQ after multiple retries")

    def reconnect(self):
        logger.warning("Reconnecting to RabbitMQ...")
        self.is_connected = False
        try:
            if self.connection and not self.connection.is_closed:
                self.connection.close()
        except Exception:
            pass
        time.sleep(config.RABBITMQ_RECONNECT_DELAY)
        self.connect()

    def consume(self, callback):
        if not self.is_connected:
            raise RuntimeError("RabbitMQ not connected")
        self.channel.basic_consume(
            queue=config.RABBITMQ_QUEUE_CONSUME,
            on_message_callback=callback,
            auto_ack=False,
        )
        logger.info(f"Starting to consume from: {config.RABBITMQ_QUEUE_CONSUME}")
        try:
            self.channel.start_consuming()
        except pika.exceptions.AMQPConnectionError as e:
            logger.error(f"AMQP connection error during consume: {e}")
            self.reconnect()
            self.consume(callback)

    def ack(self, channel, delivery_tag):
        try:
            channel.basic_ack(delivery_tag=delivery_tag)
        except Exception as e:
            logger.error(f"Failed to ack message: {e}")

    def nack(self, channel, delivery_tag, requeue=False):
        try:
            channel.basic_nack(delivery_tag=delivery_tag, requeue=requeue)
        except Exception as e:
            logger.error(f"Failed to nack message: {e}")

    def close(self):
        try:
            if self.channel and self.channel.is_open:
                self.channel.stop_consuming()
            if self.connection and not self.connection.is_closed:
                self.connection.close()
            logger.info("RabbitMQ connection closed")
        except Exception as e:
            logger.error(f"Error closing RabbitMQ: {e}")


rabbitmq_service = RabbitMQService()
