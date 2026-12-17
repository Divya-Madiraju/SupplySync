import React from "react";
import { PageHeader } from "../components/ui/PageHeader";

interface ModulePlaceholderPageProps {
  title: string;
  description: string;
}

export const ModulePlaceholderPage: React.FC<ModulePlaceholderPageProps> = ({
  title,
  description,
}) => {
  return (
    <div>
      <PageHeader title={title} subtitle={description} />
      <div className="rounded-md border border-slate-200 bg-white p-6 text-sm text-slate-600">
        Module workspace initialized. Connect domain endpoints in the corresponding module PR.
      </div>
    </div>
  );
};
