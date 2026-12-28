variable "aws_region" {
  type    = string
  default = "ap-south-1"
}

variable "project_name" {
  type    = string
  default = "ai-sre"
}

variable "cluster_version" {
  type    = string
  default = "1.37"
}

variable "vpc_cidr" {
  type    = string
  default = "10.0.0.0/16"
}

variable "instance_type" {
  type    = string
  default = "m7i-flex.large"
}

variable "desired_nodes" {
  type    = number
  default = 2
}

variable "min_nodes" {
  type    = number
  default = 2
}

variable "max_nodes" {
  type    = number
  default = 3
}

variable "allowed_public_cidrs" {
  type = list(string)

  validation {
    condition = (
      length(var.allowed_public_cidrs) > 0 &&
      alltrue([
        for cidr in var.allowed_public_cidrs :
        can(cidrhost(cidr, 0)) && cidr != "0.0.0.0/0"
      ])
    )
    error_message = "Provide restricted public CIDR ranges."
  }
}

variable "ecr_repositories" {
  type = set(string)

  default = [
    "devsecops-user-service",
    "devsecops-product-service",
    "devsecops-order-service",
    "devsecops-frontend",
    "ai-sre-backend",
    "ai-sre-dashboard"
  ]
}
