#include "rclcpp/rclcpp.hpp"
#include "swiftpro/msg/position.hpp"  
#include <chrono>
#include <thread>

class PositionPublisher : public rclcpp::Node {
public:
    PositionPublisher() : Node("position_publisher") {
        publisher_ = this->create_publisher<swiftpro::msg::Position>(
            "/position_write_topic", 10);
        RCLCPP_INFO(this->get_logger(), "节点初始化完成，等待定时器触发发布...");

        timer_ = this->create_wall_timer(
            std::chrono::seconds(1), 
            std::bind(&PositionPublisher::publish_position, this)); 
    }

private:
    void publish_position() {
        auto msg = swiftpro::msg::Position();

        msg.x = 200.0;  
        msg.y = 80.0;   
        msg.z = 100.0; 
        publisher_->publish(msg);
        RCLCPP_INFO(this->get_logger(), "已发布位置：x=%f, y=%f, z=%f", msg.x, msg.y, msg.z);  

        std::this_thread::sleep_for(std::chrono::seconds(3));

        msg.x = 150.0;  
        msg.y = -100.0;   
        msg.z = 150.0; 
        publisher_->publish(msg);
        RCLCPP_INFO(this->get_logger(), "已发布位置：x=%f, y=%f, z=%f", msg.x, msg.y, msg.z);  
        
        std::this_thread::sleep_for(std::chrono::seconds(3));
        
    }

    rclcpp::Publisher<swiftpro::msg::Position>::SharedPtr publisher_; 
    rclcpp::TimerBase::SharedPtr timer_;  
};

int main(int argc, char *argv[]) {
    rclcpp::init(argc, argv);  
    auto node = std::make_shared<PositionPublisher>();  
    rclcpp::spin(node);  
    rclcpp::shutdown();  
    return 0;
}