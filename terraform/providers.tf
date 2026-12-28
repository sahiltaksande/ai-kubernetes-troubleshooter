provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project     = "ai-sre-platform"
      Environment = "dev"
      ManagedBy   = "Terraform"
    }
  }
}
