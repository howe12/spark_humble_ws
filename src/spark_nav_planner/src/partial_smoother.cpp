#include "spark_nav_planner/partial_smoother.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <limits>
#include <vector>

#include <pluginlib/class_list_macros.hpp>

namespace spark_nav_planner
{

void PartialSmoother::configure(
  const rclcpp_lifecycle::LifecycleNode::WeakPtr & parent,
  std::string name,
  std::shared_ptr<tf2_ros::Buffer> /*tf*/,
  std::shared_ptr<nav2_costmap_2d::CostmapSubscriber> /*costmap_sub*/,
  std::shared_ptr<nav2_costmap_2d::FootprintSubscriber> /*footprint_sub*/)
{
  node_ = parent.lock();
  if (!node_) {
    throw std::runtime_error("PartialSmoother: parent node expired");
  }
  name_ = name;
  const std::string prefix = name_ + ".";
  auto declare = [&](const std::string & key, const auto & def) {
      const std::string full = prefix + key;
      if (!node_->has_parameter(full)) {
        node_->declare_parameter(full, def);
      }
    };
  declare("start_margin", 0.8);
  declare("end_margin", 0.5);
  declare("max_shift", 0.05);
  declare("window_size", 5);
  declare("iterations", 2);

  start_margin_ = node_->get_parameter(prefix + "start_margin").as_double();
  end_margin_ = node_->get_parameter(prefix + "end_margin").as_double();
  max_shift_ = node_->get_parameter(prefix + "max_shift").as_double();
  window_size_ = static_cast<int>(node_->get_parameter(prefix + "window_size").as_int());
  iterations_ = static_cast<int>(node_->get_parameter(prefix + "iterations").as_int());

  RCLCPP_INFO(
    node_->get_logger(),
    "PartialSmoother '%s': start_margin=%.2f end_margin=%.2f window=%d max_shift=%.3f",
    name_.c_str(), start_margin_, end_margin_, window_size_, max_shift_);
}

void PartialSmoother::cleanup() {}
void PartialSmoother::activate() {}
void PartialSmoother::deactivate() {}

bool PartialSmoother::smooth(
  nav_msgs::msg::Path & path,
  const rclcpp::Duration & max_time)
{
  const size_t n = path.poses.size();
  if (n < 5) {
    return true;
  }

  const auto start = std::chrono::steady_clock::now();
  const auto limit = std::chrono::duration<double>(max_time.seconds());

  std::vector<double> s(n, 0.0);
  for (size_t i = 1; i < n; ++i) {
    const double dx = path.poses[i].pose.position.x - path.poses[i - 1].pose.position.x;
    const double dy = path.poses[i].pose.position.y - path.poses[i - 1].pose.position.y;
    s[i] = s[i - 1] + std::hypot(dx, dy);
  }
  const double total = s.back();
  if (total <= start_margin_ + end_margin_ + 1e-6) {
    return true;
  }

  std::vector<double> x(n), y(n), ox(n), oy(n);
  for (size_t i = 0; i < n; ++i) {
    x[i] = ox[i] = path.poses[i].pose.position.x;
    y[i] = oy[i] = path.poses[i].pose.position.y;
  }

  const int half = std::max(1, window_size_ / 2);
  for (int it = 0; it < iterations_; ++it) {
    std::vector<double> nx = x, ny = y;
    for (size_t i = 1; i + 1 < n; ++i) {
      if (s[i] <= start_margin_ || (total - s[i]) <= end_margin_) {
        continue;
      }
      if (std::chrono::steady_clock::now() - start > limit) {
        return false;
      }
      double sum_w = 0.0, sum_x = 0.0, sum_y = 0.0;
      for (int k = -half; k <= half; ++k) {
        const int j = static_cast<int>(i) + k;
        if (j <= 0 || j >= static_cast<int>(n) - 1) {
          continue;
        }
        const double w = static_cast<double>(half + 1 - std::abs(k));
        sum_w += w;
        sum_x += w * x[j];
        sum_y += w * y[j];
      }
      if (sum_w <= 0.0) {
        continue;
      }
      double tx = sum_x / sum_w;
      double ty = sum_y / sum_w;
      const double dx = tx - ox[i];
      const double dy = ty - oy[i];
      const double d = std::hypot(dx, dy);
      if (d > max_shift_ && d > 1e-9) {
        tx = ox[i] + dx * max_shift_ / d;
        ty = oy[i] + dy * max_shift_ / d;
      }
      nx[i] = tx;
      ny[i] = ty;
    }
    x.swap(nx);
    y.swap(ny);
  }

  for (size_t i = 0; i < n; ++i) {
    path.poses[i].pose.position.x = x[i];
    path.poses[i].pose.position.y = y[i];
  }
  return true;
}

}  // namespace spark_nav_planner

PLUGINLIB_EXPORT_CLASS(spark_nav_planner::PartialSmoother, nav2_core::Smoother)
