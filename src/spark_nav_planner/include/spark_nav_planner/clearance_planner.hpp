#pragma once

#include <memory>
#include <string>
#include <vector>

#include <nav2_core/global_planner.hpp>
#include <nav2_costmap_2d/costmap_2d_ros.hpp>
#include <rclcpp_lifecycle/lifecycle_node.hpp>
#include <tf2_ros/buffer.h>

namespace spark_nav_planner
{

class ClearancePlanner : public nav2_core::GlobalPlanner
{
public:
  ClearancePlanner() = default;
  ~ClearancePlanner() override = default;

  void configure(
    const rclcpp_lifecycle::LifecycleNode::WeakPtr & parent,
    std::string name,
    std::shared_ptr<tf2_ros::Buffer> tf,
    std::shared_ptr<nav2_costmap_2d::Costmap2DROS> costmap_ros) override;

  void cleanup() override;
  void activate() override;
  void deactivate() override;

  nav_msgs::msg::Path createPlan(
    const geometry_msgs::msg::PoseStamped & start,
    const geometry_msgs::msg::PoseStamped & goal) override;

private:
  using Costmap2D = nav2_costmap_2d::Costmap2D;

  bool findFreeCell(
    Costmap2D * costmap, double wx, double wy,
    unsigned int & mx, unsigned int & my) const;

  bool cellFree(Costmap2D * costmap, unsigned int mx, unsigned int my) const;

  void buildClearance(
    Costmap2D * costmap, std::vector<float> & clearance_cells) const;

  rclcpp_lifecycle::LifecycleNode::SharedPtr node_;
  std::shared_ptr<nav2_costmap_2d::Costmap2DROS> costmap_ros_;
  std::shared_ptr<tf2_ros::Buffer> tf_;
  std::string name_;
  bool allow_unknown_{false};
  double clearance_weight_{2.0};
  double clearance_sigma_{0.25};
  double tolerance_{0.25};
  int max_iterations_{1000000};
};

}  // namespace spark_nav_planner
