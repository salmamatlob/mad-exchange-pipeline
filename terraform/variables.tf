# The only input: where the shared config lives. Every name/region comes from that file,
# the same file the Python collector reads -> nothing hardcoded twice.
variable "config_path" {
  description = "Path to the pipeline config shared by Terraform and the collector"
  type        = string
  default     = "../collect/config/pipeline.yaml"
}
