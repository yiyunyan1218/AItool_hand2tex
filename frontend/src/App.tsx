import { ChangeEvent, useEffect, useMemo, useState } from "react";
import {
  buildDownloadUrl,
  compilePdf,
  CompileResponse,
  exportZip,
  ExportResponse,
  getJob,
  getJobFiles,
  getHealth,
  getJobPages,
  getOutputText,
  JobMetadata,
  JobStatus,
  OutputFile,
  PageAsset,
  repairLatex,
  RepairResponse,
  startConversion,
  uploadFile,
  UploadResponse,
} from "./api/client";

type BackendState = "checking" | "ok" | "error";
type UploadState = "idle" | "ready" | "uploading" | "uploaded" | "error";
type CompileState = "idle" | "compiling" | "success" | "failed" | "error";
type RepairState = "idle" | "repairing" | "success" | "failed" | "error";
type ExportState = "idle" | "exporting" | "success" | "error";
type ConvertState = "idle" | "starting" | "running" | "completed" | "failed" | "error";
type ResultTab = "recognition" | "latex" | "log" | "export";

const MAX_UPLOAD_BYTES = 20 * 1024 * 1024;
const SUPPORTED_EXTENSIONS = [".png", ".jpg", ".jpeg", ".webp", ".pdf"];

export default function App() {
  const [backendState, setBackendState] = useState<BackendState>("checking");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [uploadState, setUploadState] = useState<UploadState>("idle");
  const [uploadError, setUploadError] = useState<string>("");
  const [uploadedJob, setUploadedJob] = useState<UploadResponse | null>(null);
  const [jobMetadata, setJobMetadata] = useState<JobMetadata | null>(null);
  const [pages, setPages] = useState<PageAsset[]>([]);
  const [selectedPageNumber, setSelectedPageNumber] = useState<number | null>(
    null,
  );
  const [previewError, setPreviewError] = useState<string>("");
  const [compileState, setCompileState] = useState<CompileState>("idle");
  const [compileResult, setCompileResult] = useState<CompileResponse | null>(
    null,
  );
  const [compileError, setCompileError] = useState<string>("");
  const [repairState, setRepairState] = useState<RepairState>("idle");
  const [repairResult, setRepairResult] = useState<RepairResponse | null>(null);
  const [repairError, setRepairError] = useState<string>("");
  const [exportState, setExportState] = useState<ExportState>("idle");
  const [exportResult, setExportResult] = useState<ExportResponse | null>(null);
  const [outputFiles, setOutputFiles] = useState<OutputFile[]>([]);
  const [exportError, setExportError] = useState<string>("");
  const [convertState, setConvertState] = useState<ConvertState>("idle");
  const [convertError, setConvertError] = useState<string>("");
  const [activeTab, setActiveTab] = useState<ResultTab>("recognition");
  const [markdownText, setMarkdownText] = useState<string>("");
  const [latexText, setLatexText] = useState<string>("");
  const [logText, setLogText] = useState<string>("");

  useEffect(() => {
    getHealth()
      .then(() => setBackendState("ok"))
      .catch(() => setBackendState("error"));
  }, []);

  useEffect(() => {
    if (!uploadedJob || !jobMetadata || !isActiveJobStatus(jobMetadata.status)) {
      return;
    }

    const intervalId = window.setInterval(() => {
      refreshJob(uploadedJob.job_id);
    }, 1500);

    return () => window.clearInterval(intervalId);
  }, [uploadedJob, jobMetadata?.status]);

  const validationMessage = useMemo(
    () => validateSelectedFile(selectedFile),
    [selectedFile],
  );
  const canUpload =
    backendState === "ok" &&
    selectedFile !== null &&
    validationMessage === "" &&
    uploadState !== "uploading";

  const statusText =
    backendState === "checking"
      ? "正在检查后端连接"
      : backendState === "ok"
        ? "后端已连接"
        : "后端暂不可用";

  function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0] ?? null;
    setSelectedFile(file);
    setUploadedJob(null);
    setJobMetadata(null);
    setPages([]);
    setSelectedPageNumber(null);
    setPreviewError("");
    setUploadError("");
    setCompileState("idle");
    setCompileResult(null);
    setCompileError("");
    setRepairState("idle");
    setRepairResult(null);
    setRepairError("");
    setExportState("idle");
    setExportResult(null);
    setOutputFiles([]);
    setExportError("");
    setConvertState("idle");
    setConvertError("");
    setActiveTab("recognition");
    setMarkdownText("");
    setLatexText("");
    setLogText("");
    setUploadState(file ? "ready" : "idle");
  }

  async function handleUpload() {
    if (!selectedFile || validationMessage) {
      return;
    }

    setUploadState("uploading");
    setUploadError("");

    try {
      const response = await uploadFile(selectedFile);
      setUploadedJob(response);
      setJobMetadata(uploadResponseToJobMetadata(response));
      setUploadState("uploaded");
      await loadPages(response.job_id);
      await loadOutputArtifacts(response.job_id);
    } catch (error) {
      setUploadState("error");
      setUploadError(
        error instanceof Error ? error.message : "上传失败，请检查文件后重试。",
      );
    }
  }

  async function loadPages(jobId: string) {
    setPreviewError("");

    try {
      const response = await getJobPages(jobId);
      setPages(response.pages);
      setSelectedPageNumber(response.pages[0]?.page_number ?? null);
    } catch (error) {
      setPages([]);
      setSelectedPageNumber(null);
      setPreviewError(
        error instanceof Error ? error.message : "页面预览加载失败。",
      );
    }
  }

  async function handleCompile() {
    if (!uploadedJob) {
      return;
    }

    setCompileState("compiling");
    setCompileResult(null);
    setCompileError("");

    try {
      const response = await compilePdf(uploadedJob.job_id);
      setCompileResult(response);
      setCompileState(response.success ? "success" : "failed");
      await refreshJob(uploadedJob.job_id);
      await loadOutputArtifacts(uploadedJob.job_id);
      setActiveTab("log");
    } catch (error) {
      setCompileState("error");
      setCompileError(
        error instanceof Error ? error.message : "编译失败，请先生成 LaTeX。",
      );
    }
  }

  async function handleRepair() {
    if (!uploadedJob) {
      return;
    }

    setRepairState("repairing");
    setRepairResult(null);
    setRepairError("");

    try {
      const response = await repairLatex(uploadedJob.job_id);
      setRepairResult(response);
      setRepairState(response.success ? "success" : "failed");
      await refreshJob(uploadedJob.job_id);
      await loadOutputArtifacts(uploadedJob.job_id);
      setActiveTab("log");
    } catch (error) {
      setRepairState("error");
      setRepairError(
        error instanceof Error ? error.message : "自动修复失败，请先完成编译。",
      );
    }
  }

  async function loadOutputFiles(jobId: string) {
    setExportError("");

    try {
      const response = await getJobFiles(jobId);
      setOutputFiles(response.files);
    } catch (error) {
      setOutputFiles([]);
      setExportError(
        error instanceof Error ? error.message : "导出文件列表加载失败。",
      );
    }
  }

  async function loadOutputArtifacts(jobId: string) {
    await loadOutputFiles(jobId);
    const [md, tex, log] = await Promise.all([
      loadOptionalOutputText(jobId, "md"),
      loadOptionalOutputText(jobId, "tex"),
      loadOptionalOutputText(jobId, "log"),
    ]);
    setMarkdownText(md);
    setLatexText(tex);
    setLogText(log);
  }

  async function loadOptionalOutputText(jobId: string, fileKey: string) {
    try {
      return await getOutputText(jobId, fileKey);
    } catch {
      return "";
    }
  }

  async function refreshJob(jobId: string) {
    try {
      const metadata = await getJob(jobId);
      setJobMetadata(metadata);
      if (metadata.status === "completed") {
        setConvertState("completed");
        await loadOutputArtifacts(jobId);
      } else if (metadata.status === "failed") {
        setConvertState("failed");
        setConvertError(metadata.error_summary ?? "转换失败。");
        await loadOutputArtifacts(jobId);
      } else if (isActiveJobStatus(metadata.status)) {
        setConvertState("running");
      }
    } catch (error) {
      setConvertState("error");
      setConvertError(
        error instanceof Error ? error.message : "任务状态刷新失败。",
      );
    }
  }

  async function handleStartConversion() {
    if (!uploadedJob) {
      return;
    }

    setConvertState("starting");
    setConvertError("");
    setCompileResult(null);
    setCompileError("");
    setRepairResult(null);
    setRepairError("");
    setExportResult(null);
    setExportError("");

    try {
      const response = await startConversion(uploadedJob.job_id);
      setJobMetadata((current) =>
        current ? { ...current, status: response.status } : current,
      );
      setConvertState("running");
      await refreshJob(uploadedJob.job_id);
    } catch (error) {
      setConvertState("error");
      setConvertError(
        error instanceof Error ? error.message : "启动转换失败。",
      );
    }
  }

  async function handleExportZip() {
    if (!uploadedJob) {
      return;
    }

    setExportState("exporting");
    setExportResult(null);
    setExportError("");

    try {
      const response = await exportZip(uploadedJob.job_id);
      setExportResult(response);
      setExportState("success");
      await refreshJob(uploadedJob.job_id);
      await loadOutputArtifacts(uploadedJob.job_id);
      setActiveTab("export");
    } catch (error) {
      setExportState("error");
      setExportError(
        error instanceof Error ? error.message : "导出 ZIP 失败。",
      );
    }
  }

  const selectedPage =
    pages.find((page) => page.page_number === selectedPageNumber) ?? null;

  return (
    <main className="app-shell">
      <header className="top-bar">
        <div>
          <h1>HandNote2TeX</h1>
          <p>手写数学笔记结构化转换工具</p>
        </div>
        <span className={`status-badge status-${backendState}`}>
          {statusText}
        </span>
      </header>

      <section className="workspace">
        <aside className="panel upload-panel">
          <h2>上传区域</h2>
          <label className="file-picker">
            <span>选择文件</span>
            <input
              type="file"
              accept=".png,.jpg,.jpeg,.webp,.pdf,image/png,image/jpeg,image/webp,application/pdf"
              onChange={handleFileChange}
            />
          </label>

          {selectedFile ? (
            <dl className="file-summary">
              <div>
                <dt>文件名</dt>
                <dd>{selectedFile.name}</dd>
              </div>
              <div>
                <dt>大小</dt>
                <dd>{formatFileSize(selectedFile.size)}</dd>
              </div>
            </dl>
          ) : (
            <p>支持 PNG、JPG、JPEG、WEBP 和 PDF，单个文件不超过 20MB。</p>
          )}

          {validationMessage && (
            <p className="message message-error">{validationMessage}</p>
          )}
          {uploadError && <p className="message message-error">{uploadError}</p>}
          {uploadedJob && (
            <dl className="job-summary">
              <div>
                <dt>任务</dt>
                <dd>{uploadedJob.job_id}</dd>
              </div>
              <div>
                <dt>状态</dt>
                <dd>{jobMetadata?.status ?? uploadedJob.status}</dd>
              </div>
              <div>
                <dt>页数</dt>
                <dd>{jobMetadata?.page_count ?? uploadedJob.page_count}</dd>
              </div>
              <div>
                <dt>修复轮次</dt>
                <dd>{jobMetadata?.repair_rounds ?? 0}</dd>
              </div>
            </dl>
          )}

          <button
            className="primary-button"
            type="button"
            disabled={!canUpload}
            onClick={handleUpload}
          >
            {uploadState === "uploading" ? "上传中" : "上传"}
          </button>
        </aside>

        <section className="preview">
          <h2>页面预览</h2>
          {previewError && <p className="message message-error">{previewError}</p>}
          {pages.length > 0 ? (
            <div className="preview-layout">
              <div className="page-list" aria-label="页面列表">
                {pages.map((page) => (
                  <button
                    className={
                      page.page_number === selectedPageNumber ? "active" : ""
                    }
                    key={page.page_id}
                    type="button"
                    onClick={() => setSelectedPageNumber(page.page_number)}
                  >
                    {page.page_number}
                  </button>
                ))}
              </div>
              {selectedPage && (
                <img
                  className="page-preview-image"
                  src={selectedPage.processed_url}
                  alt={`第 ${selectedPage.page_number} 页预览`}
                />
              )}
            </div>
          ) : (
            <p>上传图片或 PDF 后显示页面预览。</p>
          )}
        </section>

        <aside className="panel">
          <h2>结果</h2>
          <div className="tabs">
            <button
              className={activeTab === "recognition" ? "active" : ""}
              type="button"
              onClick={() => setActiveTab("recognition")}
            >
              识别结果
            </button>
            <button
              className={activeTab === "latex" ? "active" : ""}
              type="button"
              onClick={() => setActiveTab("latex")}
            >
              LaTeX 源码
            </button>
            <button
              className={activeTab === "log" ? "active" : ""}
              type="button"
              onClick={() => setActiveTab("log")}
            >
              编译日志
            </button>
            <button
              className={activeTab === "export" ? "active" : ""}
              type="button"
              onClick={() => setActiveTab("export")}
            >
              导出文件
            </button>
          </div>
          <div className="result-actions">
            <button
              className="primary-button"
              type="button"
              disabled={
                !uploadedJob ||
                convertState === "starting" ||
                convertState === "running"
              }
              onClick={handleStartConversion}
            >
              {convertState === "starting" || convertState === "running"
                ? "转换中"
                : "开始转换"}
            </button>
            <button
              className="secondary-button"
              type="button"
              disabled={!uploadedJob || compileState === "compiling"}
              onClick={handleCompile}
            >
              {compileState === "compiling" ? "编译中" : "编译 PDF"}
            </button>
            <button
              className="secondary-button"
              type="button"
              disabled={!uploadedJob || repairState === "repairing"}
              onClick={handleRepair}
            >
              {repairState === "repairing" ? "修复中" : "自动修复"}
            </button>
            <button
              className="secondary-button"
              type="button"
              disabled={!uploadedJob || exportState === "exporting"}
              onClick={handleExportZip}
            >
              {exportState === "exporting" ? "导出中" : "导出 ZIP"}
            </button>
          </div>
          <div className="convert-summary">
            {jobMetadata && (
              <dl className="job-summary">
                <div>
                  <dt>当前状态</dt>
                  <dd>{jobMetadata.status}</dd>
                </div>
                <div>
                  <dt>已生成</dt>
                  <dd>{Object.keys(jobMetadata.outputs).length} 个产物</dd>
                </div>
              </dl>
            )}
            {convertState === "completed" && (
              <p className="message message-success">转换完成，可以下载结果。</p>
            )}
            {(convertState === "failed" || convertState === "error") &&
              convertError && (
                <p className="message message-error">{convertError}</p>
              )}
          </div>
          <div className="result-view">
            {activeTab === "recognition" && (
              markdownText ? (
                <pre className="artifact-pre">{markdownText}</pre>
              ) : (
                <p className="empty-state">完成识别或一键转换后显示 faithful.md。</p>
              )
            )}
            {activeTab === "latex" && (
              latexText ? (
                <pre className="artifact-pre">{latexText}</pre>
              ) : (
                <p className="empty-state">生成 LaTeX 后显示 main.tex。</p>
              )
            )}
            {activeTab === "log" && (
              <div className="log-tab">
                {compileResult && (
                  <p
                    className={
                      compileResult.success
                        ? "message message-success"
                        : "message message-error"
                    }
                  >
                    {compileResult.success ? "PDF 编译成功。" : "PDF 编译失败。"}
                  </p>
                )}
                {repairResult && (
                  <p
                    className={
                      repairResult.success
                        ? "message message-success"
                        : "message message-error"
                    }
                  >
                    {repairResult.success ? "自动修复成功。" : "自动修复失败。"}
                  </p>
                )}
                {compileError && (
                  <p className="message message-error">{compileError}</p>
                )}
                {repairError && (
                  <p className="message message-error">{repairError}</p>
                )}
                {logText ? (
                  <pre className="artifact-pre log-preview">{logText}</pre>
                ) : (
                  <p className="empty-state">编译或修复后显示 compile.log。</p>
                )}
              </div>
            )}
            {activeTab === "export" && (
              <div className="export-summary">
                {exportResult && (
                  <p className="message message-success">
                    ZIP 已生成，包含 {exportResult.included_files.length} 个文件。
                  </p>
                )}
                {exportError && (
                  <p className="message message-error">{exportError}</p>
                )}
                {uploadedJob ? (
                  outputFiles.length > 0 ? (
                    <ul className="download-list">
                      {outputFiles.map((file) => (
                        <li key={file.key}>
                          <div>
                            <strong>{file.label}</strong>
                            <span>{file.path}</span>
                          </div>
                          {file.exists ? (
                            <a
                              href={buildDownloadUrl(uploadedJob.job_id, file.key)}
                              download
                            >
                              下载
                            </a>
                          ) : (
                            <span className="missing-file">未生成</span>
                          )}
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="empty-state">暂无可导出文件。</p>
                  )
                ) : (
                  <p className="empty-state">上传并生成结果后，可在这里下载单文件或 ZIP。</p>
                )}
              </div>
            )}
          </div>
        </aside>
      </section>
    </main>
  );
}

function validateSelectedFile(file: File | null): string {
  if (!file) {
    return "";
  }

  if (file.size === 0) {
    return "不能上传空文件。";
  }

  if (file.size > MAX_UPLOAD_BYTES) {
    return "文件不能超过 20MB。";
  }

  const filename = file.name.toLowerCase();
  const isSupported = SUPPORTED_EXTENSIONS.some((extension) =>
    filename.endsWith(extension),
  );

  if (!isSupported) {
    return "仅支持 PNG、JPG、JPEG、WEBP 或 PDF。";
  }

  return "";
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) {
    return `${bytes} B`;
  }

  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }

  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

function isActiveJobStatus(status: JobStatus): boolean {
  return [
    "recognizing",
    "structuring",
    "generating_markdown",
    "generating_latex",
    "compiling",
    "repairing",
    "exporting",
  ].includes(status);
}

function uploadResponseToJobMetadata(response: UploadResponse): JobMetadata {
  const now = new Date().toISOString();
  return {
    job_id: response.job_id,
    original_filename: response.original_filename,
    input_type: response.input_type,
    page_count: response.page_count,
    status: response.status,
    created_at: now,
    updated_at: now,
    error_summary: null,
    repair_rounds: 0,
    compile_duration_seconds: null,
    outputs: {},
  };
}
