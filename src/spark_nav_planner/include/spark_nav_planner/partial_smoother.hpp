#pragma once

#include <memory>
#include <string>
#include <vector>

#include <nav2_core/smoother.hpp>
#include <nav2_costmap_2d/costmap_subscriber.hpp>
#include <nav2_costmap_2d/footprint_subscriber.hpp>
#include <rclcpp_lifecycle/lifecycle_node.hpp>
#include <tf2_ros/buffer.h>

namespace spark_nav_planner
{

class PartialSmoother : public nav2_core::Smoother
{
public:
  PartialSmoother() = default;
  ~PartialSmoother() override = default;

  void configure(
    const rclcpp_lifecycle::LifecycleNode::WeakPtr & parent,
    std::string name,
    std::shared_ptr<tf2_ros::Buffer> tf,
    std::shared_ptr<nav2_costmap_2d::CostmapSubscriber> costmap_sub,
    std::shared_ptr<nav2_costmap_2d::FootprintSubscriber> footprint_sub) override;

  void cleanup() override;
  void activate() override;
  void deactivate() override;

  bool smooth(
    nav_msgs::msg::Path & path,
    const rclcpp::Duration & max_time) override;

private:
  rclcpp_lifecycle::LifecycleNode::SharedPtr node_;
  std::string name_;
  double start_margin_{0.8};
  double end_margin_{0.5};
  double max_shift_{0.05};
  int window_size_{5};
  int iterations_{2};
};

}  // namespace spark_nav_planner
