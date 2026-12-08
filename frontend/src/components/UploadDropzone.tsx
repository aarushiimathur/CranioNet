import { Upload, FileUp, Loader2 } from "lucide-react";
import { useState, useCallback, useRef } from "react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

interface Props {
  onUploadComplete?: () => void;
  onFileReady?: (file: File) => void;
  uploading?: boolean;
}

const UploadDropzone = ({ onUploadComplete, onFileReady, uploading = false }: Props) => {
  const [dragging, setDragging] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const handleFile = useCallback(
    (f: File) => {
      setFile(f);

      if (onFileReady) {
        onFileReady(f);
      } else {
        setTimeout(() => {
          onUploadComplete?.();
        }, 1500);
      }
    },
    [onFileReady, onUploadComplete]
  );

  const handleDrop = useCallback(
    (e: React.DragEvent<HTMLDivElement>) => {
      e.preventDefault();
      setDragging(false);
      const f = e.dataTransfer.files?.[0];
      if (f) handleFile(f);
    },
    [handleFile]
  );

  const handleSelect = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      const f = e.target.files?.[0];
      console.log("Selected file:", f);
      if (f) handleFile(f);
      e.target.value = "";
    },
    [handleFile]
  );

  const openFilePicker = () => {
    fileInputRef.current?.click();
  };

  if (uploading && file) {
    return (
      <div className="flex flex-col items-center gap-4 rounded-2xl border-2 border-primary/30 bg-primary/5 p-10 text-center">
        <Loader2 className="h-14 w-14 animate-spin text-primary" />
        <h3 className="font-display text-xl font-semibold">Uploading...</h3>
        <p className="text-sm text-muted-foreground">{file.name}</p>
      </div>
    );
  }

  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={handleDrop}
      className={cn(
        "relative flex cursor-pointer flex-col items-center gap-4 rounded-2xl border-2 border-dashed p-12 text-center transition-all duration-300",
        dragging
          ? "scale-[1.01] border-primary bg-primary/5"
          : "border-border hover:border-primary/40 hover:bg-muted/30"
      )}
    >
      <div className="flex h-16 w-16 items-center justify-center rounded-full bg-primary/10">
        {file ? (
          <FileUp className="h-8 w-8 animate-pulse-soft text-primary" />
        ) : (
          <Upload className="h-8 w-8 text-primary" />
        )}
      </div>

      {file ? (
        <>
          <p className="font-medium">{file.name}</p>
          <p className="text-sm text-muted-foreground">Preparing...</p>
        </>
      ) : (
        <>
          <h3 className="font-display text-lg font-semibold">
            Drag & drop your 3D scan file
          </h3>
          <p className="text-sm text-muted-foreground">or click to browse</p>

          <Button
            type="button"
            variant="hero"
            className="mt-2 cursor-pointer"
            onClick={openFilePicker}
          >
            Select File
          </Button>

          <input
            ref={fileInputRef}
            type="file"
            className="hidden"
            onChange={handleSelect}
            accept=".stl,.obj,.ply,.gltf,.glb,.nii,.nii.gz"
          />
        </>
      )}
    </div>
  );
};

export default UploadDropzone;