import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest, ApiError } from "../api/client";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type { PaginatedResponse, Role, User } from "../types/api";

export const AdminPage: React.FC = () => {
  const { organization, hasPermission } = useAuth();
  const [users, setUsers] = useState<User[]>([]);
  const [roles, setRoles] = useState<Role[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [newEmail, setNewEmail] = useState("");
  const [newName, setNewName] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [newTitle, setNewTitle] = useState("");
  const [selectedRoleId, setSelectedRoleId] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [usersRes, rolesRes] = await Promise.all([
        apiRequest<PaginatedResponse<User>>("/organizations/users?page=1&page_size=50"),
        apiRequest<Role[]>("/organizations/roles"),
      ]);
      setUsers(usersRes.items);
      setRoles(rolesRes);
      if (rolesRes.length > 0 && !selectedRoleId) {
        setSelectedRoleId(rolesRes[0].id);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load access control data");
    } finally {
      setLoading(false);
    }
  }, [selectedRoleId]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest<User>("/organizations/users", {
        method: "POST",
        body: JSON.stringify({
          email: newEmail,
          full_name: newName,
          password: newPassword,
          job_title: newTitle || undefined,
          role_ids: selectedRoleId ? [selectedRoleId] : [],
        }),
      });
      setNewEmail("");
      setNewName("");
      setNewPassword("");
      setNewTitle("");
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create user");
    }
  };

  const userColumns: ColumnDef<User>[] = [
    {
      key: "full_name",
      header: "Name",
      render: (u) => (
        <div>
          <div className="font-medium text-slate-900">{u.full_name}</div>
          <div className="text-xs text-slate-500">{u.email}</div>
        </div>
      ),
    },
    {
      key: "job_title",
      header: "Title",
      render: (u) => <span>{u.job_title ?? "—"}</span>,
    },
    {
      key: "roles",
      header: "Assigned Roles",
      render: (u) => (
        <div className="flex flex-wrap gap-1">
          {u.is_org_admin && <StatusBadge status="Org Admin" tone="info" />}
          {u.roles.map((r) => (
            <StatusBadge key={r.id} status={r.name} tone="neutral" />
          ))}
        </div>
      ),
    },
    {
      key: "is_active",
      header: "Status",
      render: (u) => <StatusBadge status={u.is_active ? "active" : "suspended"} />,
    },
  ];

  return (
    <div>
      <PageHeader
        title="Organization & Access Control"
        subtitle={`Manage users, RBAC roles, and tenant settings for ${organization?.name}`}
        actions={
          hasPermission("audit:read") ? (
            <Link
              to="/audit-logs"
              className="rounded border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              Open Audit Explorer
            </Link>
          ) : undefined
        }
      />

      {error && (
        <div className="mb-4 rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <h2 className="mb-2.5 text-sm font-semibold text-slate-800">Organization Users</h2>
          <DataTable
            columns={userColumns}
            rows={users}
            rowKey={(u) => u.id}
            loading={loading}
          />
        </div>

        {hasPermission("users:write") && (
          <div className="rounded-md border border-slate-200 bg-white p-4 shadow-sm">
            <h2 className="mb-3 text-sm font-semibold text-slate-800">Provision User</h2>
            <form onSubmit={handleCreateUser} className="space-y-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Full Name</label>
                <input
                  type="text"
                  required
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  className="w-full rounded border border-slate-300 px-3 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Email</label>
                <input
                  type="email"
                  required
                  value={newEmail}
                  onChange={(e) => setNewEmail(e.target.value)}
                  className="w-full rounded border border-slate-300 px-3 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Job Title</label>
                <input
                  type="text"
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  className="w-full rounded border border-slate-300 px-3 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Role</label>
                <select
                  value={selectedRoleId}
                  onChange={(e) => setSelectedRoleId(e.target.value)}
                  className="w-full rounded border border-slate-300 px-3 py-1.5 text-sm"
                >
                  {roles.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Temporary Password
                </label>
                <input
                  type="password"
                  required
                  minLength={8}
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  className="w-full rounded border border-slate-300 px-3 py-1.5 text-sm"
                />
              </div>
              <button
                type="submit"
                className="w-full rounded bg-brand-600 px-3 py-2 text-sm font-medium text-white hover:bg-brand-700"
              >
                Create User
              </button>
            </form>
          </div>
        )}
      </div>
    </div>
  );
};
