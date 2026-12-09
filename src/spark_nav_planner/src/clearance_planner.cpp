#include "spark_nav_planner/clearance_planner.hpp"

#include <algorithm>
#include <cmath>
#include <limits>
#include <queue>
#include <stdexcept>
#include <utility>
#include <vector>

#include <nav2_core/exceptions.hpp>
#include <nav2_costmap_2d/cost_values.hpp>
#include <nav2_util/node_utils.hpp>
#include <geometry_msgs/msg/quaternion.hpp>
#include <pluginlib/class_list_macros.hpp>

namespace spark_nav_planner
{

namespace
{
constexpr float kInf = std::numeric_limits<float>::infinity();
constexpr float kDiag = 1.41421356237F;

struct QueueItem
{
  float f;
  float g;
  int index;
  bool operator>(const QueueItem & other) const {return f > other.f;}
};
}  // namespace

void ClearancePlanner::configure(
  const rclcpp_lifecycle::LifecycleNode::WeakPtr & parent,
  std::string name,
  std::shared_ptr<tf2_ros::Buffer> tf,
  std::shared_ptr<nav2_costmap_2d::Costmap2DROS> costmap_ros)
{
  node_ = parent.lock();
  if (!node_) {
    throw std::runtime_error("ClearancePlanner: parent node expired");
  }
  name_ = name;
  tf_ = tf;
  costmap_ros_ = costmap_ros;

  const std::string prefix = name_ + ".";
  auto declare = [&](const std::string & key, const auto & def) {
      const std::string full = prefix + key;
      if (!node_->has_parameter(full)) {
        node_->declare_parameter(full, def);
      }
    };

  declare("allow_unknown", false);
  declare("clearance_weight", 2.0);
  declare("clearance_sigma", 0.25);
  declare("tolerance", 0.25);
  declare("max_iterations", 1000000);

  allow_unknown_ = node_->get_parameter(prefix + "allow_unknown").as_bool();
  clearance_weight_ = node_->get_parameter(prefix + "clearance_weight").as_double();
  clearance_sigma_ = node_->get_parameter(prefix + "clearance_sigma").as_double();
  tolerance_ = node_->get_parameter(prefix + "tolerance").as_double();
  max_iterations_ = static_cast<int>(
    node_->get_parameter(prefix + "max_iterations").as_int());

  RCLCPP_INFO(
    node_->get_logger(),
    "ClearancePlanner '%s': weight=%.2f sigma=%.2f tolerance=%.2f",
    name_.c_str(), clearance_weight_, clearance_sigma_, tolerance_);
}

void ClearancePlanner::cleanup() {}
void ClearancePlanner::activate() {}
void ClearancePlanner::deactivate() {}

bool ClearancePlanner::cellFree(
  Costmap2D * costmap, unsigned int mx, unsigned int my) const
{
  const unsigned char c = costmap->getCost(mx, my);
  if (c == nav2_costmap_2d::NO_INFORMATION) {
    return allow_unknown_;
  }
  return c < nav2_costmap_2d::LETHAL_OBSTACLE;
}

bool ClearancePlanner::findFreeCell(
  Costmap2D * costmap, double wx, double wy,
  unsigned int & mx, unsigned int & my) const
{
  unsigned int gx = 0, gy = 0;
  if (!costmap->worldToMap(wx, wy, gx, gy)) {
    return false;
  }
  if (cellFree(costmap, gx, gy)) {
    mx = gx;
    my = gy;
    return true;
  }

  const int radius_cells = static_cast<int>(
    std::ceil(tolerance_ / std::max(1e-6, costmap->getResolution())));
  float best = kInf;
  bool found = false;
  for (int dy = -radius_cells; dy <= radius_cells; ++dy) {
    for (int dx = -radius_cells; dx <= radius_cells; ++dx) {
      const int nx = static_cast<int>(gx) + dx;
      const int ny = static_cast<int>(gy) + dy;
      if (nx < 0 || ny < 0 ||
        nx >= static_cast<int>(costmap->getSizeInCellsX()) ||
        ny >= static_cast<int>(costmap->getSizeInCellsY()))
      {
        continue;
      }
      if (!cellFree(costmap, static_cast<unsigned int>(nx), static_cast<unsigned int>(ny))) {
        continue;
      }
      const float d = std::hypot(
        static_cast<float>(dx), static_cast<float>(dy));
      if (d < best) {
        best = d;
        mx = static_cast<unsigned int>(nx);
        my = static_cast<unsigned int>(ny);
        found = true;
      }
    }
  }
  return found;
}

void ClearancePlanner::buildClearance(
  Costmap2D * costmap, std::vector<float> & clearance_cells) const
{
  const unsigned int sx = costmap->getSizeInCellsX();
  const unsigned int sy = costmap->getSizeInCellsY();
  const size_t n = static_cast<size_t>(sx) * sy;
  clearance_cells.assign(n, kInf);

  std::priority_queue<QueueItem, std::vector<QueueItem>, std::greater<QueueItem>> open;
  for (unsigned int y = 0; y < sy; ++y) {
    for (unsigned int x = 0; x < sx; ++x) {
      const unsigned char c = costmap->getCost(x, y);
      if (c >= nav2_costmap_2d::LETHAL_OBSTACLE) {
        const int idx = static_cast<int>(y * sx + x);
        clearance_cells[idx] = 0.0F;
        open.push({0.0F, 0.0F, idx});
      }
    }
  }

  const int dxs[8] = {1, -1, 0, 0, 1, 1, -1, -1};
  const int dys[8] = {0, 0, 1, -1, 1, -1, 1, -1};
  while (!open.empty()) {
    const QueueItem cur = open.top();
    open.pop();
    if (cur.g > clearance_cells[cur.index]) {
      continue;
    }
    const int cx = cur.index % sx;
    const int cy = cur.index / sx;
    for (int k = 0; k < 8; ++k) {
      const int nx = cx + dxs[k];
      const int ny = cy + dys[k];
      if (nx < 0 || ny < 0 || nx >= static_cast<int>(sx) || ny >= static_cast<int>(sy)) {
        continue;
      }
      const int nidx = ny * static_cast<int>(sx) + nx;
      const float step = (k >= 4) ? kDiag : 1.0F;
      const float nc = cur.g + step;
      if (nc < clearance_cells[nidx]) {
        clearance_cells[nidx] = nc;
        open.push({nc, nc, nidx});
      }
    }
  }
}

nav_msgs::msg::Path ClearancePlanner::createPlan(
  const geometry_msgs::msg::PoseStamped & start,
  const geometry_msgs::msg::PoseStamped & goal)
{
  if (!node_ || !costmap_ros_) {
    throw nav2_core::PlannerException("ClearancePlanner is not configured");
  }
  Costmap2D * costmap = costmap_ros_->getCostmap();
  if (!costmap) {
    throw nav2_core::PlannerException("ClearancePlanner: no costmap");
  }

  unsigned int sx0 = 0, sy0 = 0, gx0 = 0, gy0 = 0;
  if (!findFreeCell(
      costmap, start.pose.position.x, start.pose.position.y, sx0, sy0))
  {
    throw nav2_core::PlannerException("ClearancePlanner: start is outside free space");
  }
  if (!findFreeCell(
      costmap, goal.pose.position.x, goal.pose.position.y, gx0, gy0))
  {
    throw nav2_core::PlannerException("ClearancePlanner: goal is outside free space");
  }

  const unsigned int sx = costmap->getSizeInCellsX();
  const unsigned int sy = costmap->getSizeInCellsY();
  const size_t n = static_cast<size_t>(sx) * sy;
  const float res = static_cast<float>(costmap->getResolution());
  const size_t start_idx = static_cast<size_t>(sy0) * sx + sx0;
  const size_t goal_idx = static_cast<size_t>(gy0) * sx + gx0;

  std::vector<float> clearance_cells;
  buildClearance(costmap, clearance_cells);

  std::vector<float> g(n, kInf);
  std::vector<int> parent(n, -1);
  std::priority_queue<QueueItem, std::vector<QueueItem>, std::greater<QueueItem>> open;

  g[start_idx] = 0.0F;
  open.push({0.0F, 0.0F, static_cast<int>(start_idx)});

  const int dxs[8] = {1, -1, 0, 0, 1, 1, -1, -1};
  const int dys[8] = {0, 0, 1, -1, 1, -1, 1, -1};
  int iterations = 0;
  bool found = false;

  while (!open.empty() && iterations < max_iterations_) {
    const QueueItem cur = open.top();
    open.pop();
    if (cur.g > g[cur.index]) {
      continue;
    }
    ++iterations;
    if (static_cast<size_t>(cur.index) == goal_idx) {
      found = true;
      break;
    }
    const int cx = cur.index % static_cast<int>(sx);
    const int cy = cur.index / static_cast<int>(sx);
    for (int k = 0; k < 8; ++k) {
      const int nx = cx + dxs[k];
      const int ny = cy + dys[k];
      if (nx < 0 || ny < 0 || nx >= static_cast<int>(sx) || ny >= static_cast<int>(sy)) {
        continue;
      }
      if (!cellFree(costmap, static_cast<unsigned int>(nx), static_cast<unsigned int>(ny))) {
        continue;
      }
      if (k >= 4 &&
        (!cellFree(costmap, static_cast<unsigned int>(nx), static_cast<unsigned int>(cy)) ||
        !cellFree(costmap, static_cast<unsigned int>(cx), static_cast<unsigned int>(ny))))
      {
        continue;
      }
      const int nidx = ny * static_cast<int>(sx) + nx;
      const float step = (k >= 4) ? kDiag : 1.0F;
      const float clearance_m = clearance_cells[nidx] * res;
      const float edge_cost =
        step * (1.0F + static_cast<float>(clearance_weight_) *
        std::exp(-clearance_m / static_cast<float>(clearance_sigma_)));
      const float ng = g[cur.index] + edge_cost;
      if (ng < g[nidx]) {
        g[nidx] = ng;
        parent[nidx] = cur.index;
        const float h = std::hypot(
          static_cast<float>(nx) - static_cast<float>(gx0),
          static_cast<float>(ny) - static_cast<float>(gy0)) * res;
        open.push({ng + h, ng, nidx});
      }
    }
  }

  if (!found) {
    throw nav2_core::PlannerException("ClearancePlanner: no path found");
  }

  std::vector<int> indices;
  for (int at = static_cast<int>(goal_idx); at != -1; at = parent[at]) {
    indices.push_back(at);
    if (static_cast<size_t>(at) == start_idx) {
      break;
    }
  }
  std::reverse(indices.begin(), indices.end());

  nav_msgs::msg::Path path;
  path.header.frame_id = costmap_ros_->getGlobalFrameID();
  path.header.stamp = node_->now();
  path.poses.reserve(indices.size());
  for (size_t i = 0; i < indices.size(); ++i) {
    const int idx = indices[i];
    const unsigned int mx = idx % static_cast<int>(sx);
    const unsigned int my = idx / static_cast<int>(sx);
    geometry_msgs::msg::PoseStamped pose;
    pose.header = path.header;
    pose.pose.position.x = costmap->getOriginX() + (mx + 0.5) * res;
    pose.pose.position.y = costmap->getOriginY() + (my + 0.5) * res;
    pose.pose.position.z = 0.0;

    double yaw = 0.0;
    if (i + 1 < indices.size()) {
      const int nx_i = indices[i + 1];
      const int nxi = nx_i % static_cast<int>(sx);
      const int nyi = nx_i / static_cast<int>(sx);
      yaw = std::atan2(
        static_cast<double>(nyi) - static_cast<double>(my),
        static_cast<double>(nxi) - static_cast<double>(mx));
    } else if (i > 0) {
      yaw = std::atan2(
        static_cast<double>(my) - static_cast<double>(indices[i - 1] / static_cast<int>(sx)),
        static_cast<double>(mx) - static_cast<double>(indices[i - 1] % static_cast<int>(sx)));
    }
    pose.pose.orientation.z = std::sin(yaw * 0.5);
    pose.pose.orientation.w = std::cos(yaw * 0.5);
    path.poses.push_back(pose);
  }
  return path;
}

}  // namespace spark_nav_planner

PLUGINLIB_EXPORT_CLASS(spark_nav_planner::ClearancePlanner, nav2_core::GlobalPlanner)
