import rclpy
from example_interfaces.msg import String

TOPIC = "/ros2_alistirma/selam" # define a topic name for subscription and publishing

# Define a callback function to handle incoming messages
def get_message_callback(msg):
    print(f'Message received: {msg.data}')


def main():
    rclpy.init() # Initialize the ROS2 Python client library
    node = rclpy.create_node("hello_listen") # Create a ROS2 node named "hello_listen"
    node.create_subscription(String, TOPIC, get_message_callback, 10)  # Create a subscription to the specified topic with the callback function
    rclpy.spin(node) # Keep the node running to listen for incoming messages

if __name__ == "__main__":
    print("Listener node is running. Waiting for messages...")
    main()
