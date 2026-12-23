// User Profile & Profile Editing Page
import { api } from "../api.js";
import { avatarHtml, escapeHtml, toast } from "../ui.js";

export async function renderProfile(container, ctx) {
  const user = await api.get("/api/auth/me/");
  ctx.user = user;
  const profile = user.profile || {};

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h1 class="page-title">My Profile</h1>
        <p class="page-subtitle">Manage your identity, avatar, and contact details across TASKFLOW.</p>
      </div>
    </div>

    <div class="grid-dash">
      <div class="card">
        <div class="flex items-center gap-4 mb-4">
          ${avatarHtml(user, "avatar-xl")}
          <div>
            <h2 style="font-size:20px">${escapeHtml(user.display_name)}</h2>
            <p class="text-sm text-muted">@${escapeHtml(user.username)} · ${escapeHtml(user.email)}</p>
            <label class="btn btn-secondary btn-sm mt-2" style="cursor:pointer; display:inline-flex">
              Upload Avatar
              <input id="avatarFileInput" type="file" accept="image/*" hidden>
            </label>
          </div>
        </div>

        <form id="profileForm">
          <div class="form-row">
            <div class="form-group"><label class="form-label">First Name</label><input name="first_name" class="form-control" value="${escapeHtml(user.first_name)}"></div>
            <div class="form-group"><label class="form-label">Last Name</label><input name="last_name" class="form-control" value="${escapeHtml(user.last_name)}"></div>
          </div>
          <div class="form-row">
            <div class="form-group"><label class="form-label">Job Title</label><input name="job_title" class="form-control" value="${escapeHtml(user.job_title)}"></div>
            <div class="form-group"><label class="form-label">Department</label><input name="department" class="form-control" value="${escapeHtml(user.department)}"></div>
          </div>
          <div class="form-row">
            <div class="form-group"><label class="form-label">Phone</label><input name="phone" class="form-control" value="${escapeHtml(user.phone)}"></div>
            <div class="form-group"><label class="form-label">Location</label><input name="location" class="form-control" value="${escapeHtml(user.location)}"></div>
          </div>
          <div class="form-group"><label class="form-label">Bio</label><textarea name="bio" class="form-control">${escapeHtml(user.bio)}</textarea></div>
          <div class="form-group">
            <label class="form-label">Avatar Accent Color</label>
            <input name="avatar_color" type="color" class="form-control" style="width:90px; height:40px; padding:4px" value="${escapeHtml(profile.avatar_color || "#4F46E5")}">
          </div>
          <button class="btn btn-primary" type="submit">Save Profile</button>
        </form>
      </div>

      <div class="card">
        <h2 class="card-title mb-3">Account Summary</h2>
        <div class="flex-col gap-3 text-sm">
          <div class="flex justify-between"><span class="text-muted">Username</span><strong>@${escapeHtml(user.username)}</strong></div>
          <div class="flex justify-between"><span class="text-muted">Email</span><strong>${escapeHtml(user.email)}</strong></div>
          <div class="flex justify-between"><span class="text-muted">Role</span><strong>${user.is_superuser ? "Platform Admin" : "Member"}</strong></div>
          <div class="flex justify-between"><span class="text-muted">Member Since</span><strong>${new Date(user.date_joined).toLocaleDateString()}</strong></div>
          <div class="flex justify-between"><span class="text-muted">Timezone</span><strong>${escapeHtml(profile.timezone || "UTC")}</strong></div>
        </div>
      </div>
    </div>
  `;

  document.getElementById("avatarFileInput").addEventListener("change", async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    const fd = new FormData();
    fd.append("avatar", file);
    try {
      const res = await api.upload("/api/auth/me/avatar/", fd);
      ctx.user = res.user;
      ctx.updateUserUI();
      toast("Avatar updated!", "success");
      renderProfile(container, ctx);
    } catch (err) { toast(err.message, "error"); }
  });

  document.getElementById("profileForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const f = e.target;
    try {
      const res = await api.patch("/api/auth/me/", {
        first_name: f.first_name.value.trim(),
        last_name: f.last_name.value.trim(),
        job_title: f.job_title.value.trim(),
        department: f.department.value.trim(),
        phone: f.phone.value.trim(),
        location: f.location.value.trim(),
        bio: f.bio.value.trim(),
        avatar_color: f.avatar_color.value,
      });
      ctx.user = res.user;
      ctx.updateUserUI();
      toast("Profile saved!", "success");
      renderProfile(container, ctx);
    } catch (err) { toast(err.message, "error"); }
  });
}
