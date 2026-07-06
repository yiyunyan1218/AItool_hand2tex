export type HealthResponse = {
  status: string;
  service: string;
};

export type UploadResponse = {
  job_id: string;
  original_filename: string;
  input_type: "image" | "pdf" | "unknown";
  page_count: number;
  status: "uploaded";
};

export type JobStatus =
  | "uploaded"
  | "preprocessing"
  | "recognizing"
  | "structuring"
  | "generating_markdown"
  | "generating_latex"
  | "compiling"
  | "repairing"
  | "exporting"
  | "completed"
  | "failed";

export type JobMetadata = {
  job_id: string;
  original_filename: string | null;
  input_type: "image" | "pdf" | "unknown";
  page_count: number | null;
  status: JobStatus;
  created_at: string;
  updated_at: string;
  error_summary: string | null;
  repair_rounds: number;
  compile_duration_seconds: number | null;
  outputs: Record<string, string>;
};

export type ConvertResponse = {
  job_id: string;
  status: JobStatus;
  message: string;
};

export type PageAsset = {
  page_id: string;
  page_number: number;
  original_url: string;
  processed_url: string;
};

export type PageListResponse = {
  job_id: string;
  pages: PageAsset[];
};

export type CompileResponse = {
  job_id: string;
  success: boolean;
  pdf_path: string | null;
  log_path: string;
  error_summary: string | null;
  duration_seconds: number;
};

export type RepairResponse = {
  job_id: string;
  success: boolean;
  repair_rounds: number;
  final_compile_success: boolean;
  history_path: string;
  error_summary: string | null;
};

export type OutputFile = {
  key: string;
  label: string;
  path: string;
  exists: boolean;
  download_url: string;
};

export type OutputFileListResponse = {
  job_id: string;
  files: OutputFile[];
};

export type ExportResponse = {
  job_id: string;
  zip_path: string;
  included_files: string[];
};

export async function getHealth(): Promise<HealthResponse> {
  const response = await fetch("/api/health");

  if (!response.ok) {
    throw new Error("Backend health check failed");
  }

  return response.json() as Promise<HealthResponse>;
}

export async function uploadFile(file: File): Promise<UploadResponse> {
  const formData = new FormData();
  formData.append("file", file);

  const response = await fetch("/api/upload", {
    method: "POST",
    body: formData,
  });

  if (!response.ok) {
    const message = await readErrorMessage(response);
    throw new Error(message);
  }

  return response.json() as Promise<UploadResponse>;
}

export async function getJobPages(jobId: string): Promise<PageListResponse> {
  const response = await fetch(`/api/jobs/${jobId}/pages`);

  if (!response.ok) {
    const message = await readErrorMessage(response);
    throw new Error(message);
  }

  return response.json() as Promise<PageListResponse>;
}

export async function getJob(jobId: string): Promise<JobMetadata> {
  const response = await fetch(`/api/jobs/${jobId}`);

  if (!response.ok) {
    const message = await readErrorMessage(response);
    throw new Error(message);
  }

  return response.json() as Promise<JobMetadata>;
}

export async function startConversion(jobId: string): Promise<ConvertResponse> {
  const response = await fetch(`/api/convert/${jobId}`, {
    method: "POST",
  });

  if (!response.ok) {
    const message = await readErrorMessage(response);
    throw new Error(message);
  }

  return response.json() as Promise<ConvertResponse>;
}

export async function compilePdf(jobId: string): Promise<CompileResponse> {
  const response = await fetch(`/api/compile/${jobId}`, {
    method: "POST",
  });

  if (!response.ok) {
    const message = await readErrorMessage(response);
    throw new Error(message);
  }

  return response.json() as Promise<CompileResponse>;
}

export async function repairLatex(jobId: string): Promise<RepairResponse> {
  const response = await fetch(`/api/repair/${jobId}`, {
    method: "POST",
  });

  if (!response.ok) {
    const message = await readErrorMessage(response);
    throw new Error(message);
  }

  return response.json() as Promise<RepairResponse>;
}

export async function getJobFiles(jobId: string): Promise<OutputFileListResponse> {
  const response = await fetch(`/api/jobs/${jobId}/files`);

  if (!response.ok) {
    const message = await readErrorMessage(response);
    throw new Error(message);
  }

  return response.json() as Promise<OutputFileListResponse>;
}

export async function exportZip(jobId: string): Promise<ExportResponse> {
  const response = await fetch(`/api/export/${jobId}`, {
    method: "POST",
  });

  if (!response.ok) {
    const message = await readErrorMessage(response);
    throw new Error(message);
  }

  return response.json() as Promise<ExportResponse>;
}

export async function getOutputText(
  jobId: string,
  fileKey: string,
): Promise<string> {
  const response = await fetch(buildDownloadUrl(jobId, fileKey));

  if (!response.ok) {
    const message = await readErrorMessage(response);
    throw new Error(message);
  }

  return response.text();
}

export function buildDownloadUrl(jobId: string, fileKey: string): string {
  return `/api/files/${jobId}/${fileKey}`;
}

async function readErrorMessage(response: Response): Promise<string> {
  try {
    const payload = (await response.json()) as { detail?: string };
    return payload.detail || "上传失败，请检查文件后重试。";
  } catch {
    return "上传失败，请检查文件后重试。";
  }
}
