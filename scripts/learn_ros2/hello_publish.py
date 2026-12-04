import rclpy
from example_interfaces.msg import String

TOPIC = "/ros2_alistirma/selam" # define a topic name for subscription and publishing


def main():
    rclpy.init() # Initialize the ROS2 Python client library
    node = rclpy.create_node("hello_publish") # Create a ROS2 node named "hello_publish"
    publisher = node.create_publisher(String, TOPIC, 10) # Create a publisher for the specified topic with a queue size of 10

    # Define a function to send messages periodically
    def send_message():
            msg = String()
            msg.data = f"Hello ROS2"
            publisher.publish(msg)
    node.create_timer(1.0, send_message) # Create a timer to call the send_message function every 1 second
    rclpy.spin(node)


if __name__ == "__main__":
    main()
