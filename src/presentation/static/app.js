const API_BASE = '/api/v1';

let authToken = localStorage.getItem('hory_auth_token');
let currentUser = null;
let categoriesList = [];
let equipmentList = [];
let customersList = [];
let reservationsList = [];
let rentalsList = [];
let servicesList = [];
let pricingList = [];
let dispatchData = null;

const toastContainer = document.getElementById('toast-container');
const loginSection = document.getElementById('login-section');
const dashboardSection = document.getElementById('dashboard-section');
const userProfileBadge = document.getElementById('user-profile-badge');

function showToast(message, type = 'info') {
  const toast = document.createElement('div');
  toast.className = `toast toast-${type}`;
  toast.innerText = message;
  toastContainer.appendChild(toast);
  setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transition = 'opacity 0.3s ease';
    setTimeout(() => toast.remove(), 300);
  }, 3500);
}

function authHeaders() {
  const headers = { 'Content-Type': 'application/json' };
  if (authToken) headers['Authorization'] = `Bearer ${authToken}`;
  return headers;
}

function escapeHtml(str) {
  if (str === null || str === undefined) return '';
  return String(str).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

function fmtDate(iso) {
  if (!iso) return '-';
  const d = new Date(iso);
  return isNaN(d.getTime()) ? iso : d.toLocaleString('cs-CZ', { dateStyle: 'short', timeStyle: 'short' });
}

function defaultDateRange() {
  const now = new Date();
  now.setMinutes(0, 0, 0);
  const end = new Date(now.getTime() + 48 * 3600 * 1000);
  const toLocal = (dt) => {
    const pad = (n) => String(n).padStart(2, '0');
    return `${dt.getFullYear()}-${pad(dt.getMonth() + 1)}-${pad(dt.getDate())}T${pad(dt.getHours())}:${pad(dt.getMinutes())}`;
  };
  return [toLocal(now), toLocal(end)];
}

window.closeModal = function(id) {
  document.getElementById(id).classList.add('hidden');
};

// --- Tabs ---
document.querySelectorAll('.nav-tab').forEach((btn) => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('.nav-tab').forEach((b) => b.classList.remove('active'));
    document.querySelectorAll('.tab-panel').forEach((p) => p.classList.add('hidden'));
    btn.classList.add('active');
    document.getElementById(`tab-${btn.dataset.tab}`).classList.remove('hidden');
  });
});

// --- Auth ---
async function checkAuth() {
  if (!authToken) {
    showLoginView();
    return;
  }
  try {
    const res = await fetch(`${API_BASE}/auth/me`, { headers: authHeaders() });
    if (res.ok) {
      currentUser = await res.json();
      showDashboardView();
      loadAllData();
    } else {
      logout();
    }
  } catch {
    showLoginView();
  }
}

function showLoginView() {
  loginSection.classList.remove('hidden');
  dashboardSection.classList.add('hidden');
  userProfileBadge.classList.add('hidden');
}

function showDashboardView() {
  loginSection.classList.add('hidden');
  dashboardSection.classList.remove('hidden');
  userProfileBadge.classList.remove('hidden');
  if (currentUser) {
    document.getElementById('user-display-name').innerText = currentUser.full_name || currentUser.username;
    document.getElementById('user-display-role').innerText = currentUser.role === 'admin' ? 'Správce' : 'Obsluha';
    document.getElementById('user-avatar').innerText = (currentUser.full_name || currentUser.username).charAt(0).toUpperCase();
  }
}

function logout() {
  authToken = null;
  currentUser = null;
  localStorage.removeItem('hory_auth_token');
  showLoginView();
}

document.getElementById('login-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const username = document.getElementById('login-username').value.trim();
  const password = document.getElementById('login-password').value;
  const res = await fetch(`${API_BASE}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  });
  if (res.ok) {
    const data = await res.json();
    authToken = data.access_token;
    localStorage.setItem('hory_auth_token', authToken);
    showToast(`Vítejte, ${data.full_name}!`, 'success');
    checkAuth();
  } else {
    const err = await res.json();
    showToast(err.detail || 'Přihlášení selhalo.', 'error');
  }
});

document.getElementById('btn-logout').addEventListener('click', logout);

// --- Load all ---
async function loadAllData() {
  await Promise.all([
    loadCategories(),
    loadEquipment(),
    loadCustomers(),
    loadReservations(),
    loadRentals(),
    loadServices(),
    loadPricing(),
    loadDispatchAndReports(),
  ]);
}

async function loadCategories() {
  const res = await fetch(`${API_BASE}/categories`, { headers: authHeaders() });
  if (!res.ok) return;
  categoriesList = await res.json();
  const selects = ['filter-category', 'eq-category-id', 'res-category-id', 'pr-category-id'];
  selects.forEach((id) => {
    const el = document.getElementById(id);
    if (!el) return;
    const first = id === 'filter-category' ? '<option value="">Všechny kategorie</option>' : '<option value="">Vyberte kategorii...</option>';
    el.innerHTML = first + categoriesList.map((c) => `<option value="${c.id}">${escapeHtml(c.name)} (${escapeHtml(c.code)})</option>`).join('');
  });
}

async function loadEquipment() {
  const catId = document.getElementById('filter-category').value;
  const state = document.getElementById('filter-state').value;
  const url = new URL(`${window.location.origin}${API_BASE}/equipment`);
  if (catId) url.searchParams.append('category_id', catId);
  if (state) url.searchParams.append('current_state', state);
  const res = await fetch(url, { headers: authHeaders() });
  if (!res.ok) return;
  equipmentList = await res.json();
  renderEquipmentTable();
  const srvSel = document.getElementById('srv-item-id');
  srvSel.innerHTML = equipmentList
    .filter((i) => i.current_state !== 'RETIRED')
    .map((i) => `<option value="${i.id}">${escapeHtml(i.inventory_number)} – ${escapeHtml(i.category ? i.category.name : '')} (${escapeHtml(i.size_value)})</option>`)
    .join('');
}

function getStatePill(state) {
  const map = {
    AVAILABLE: ['Volné', 'status-available'],
    IN_SERVICE: ['V servisu', 'status-service'],
    RENTED: ['Půjčeno', 'status-rented'],
    RESERVED: ['Rezervováno', 'status-reserved'],
    RETIRED: ['Vyřazeno', 'status-retired'],
    ACTIVE: ['Aktivní', 'status-available'],
    EXPIRED_PENDING_RELEASE: ['Expirováno – uvolnit!', 'status-danger'],
    CONVERTED: ['Vydáno', 'status-rented'],
    RELEASED: ['Uvolněno', 'status-retired'],
    CANCELLED: ['Zrušeno', 'status-retired'],
    OPEN: ['Vypůjčeno', 'status-rented'],
    PARTIALLY_RETURNED: ['Částečně vráceno', 'status-service'],
    RETURNED: ['Vráceno', 'status-available'],
    IN_PROGRESS: ['Probíhá', 'status-service'],
    PLANNED: ['Plánováno', 'status-reserved'],
    COMPLETED: ['Dokončeno', 'status-available'],
  };
  const [label, cls] = map[state] || [state, 'status-retired'];
  return `<span class="status-pill ${cls}"><span class="status-dot"></span>${escapeHtml(label)}</span>`;
}

function renderEquipmentTable() {
  const term = document.getElementById('filter-search').value.trim().toLowerCase();
  const filtered = equipmentList.filter((it) => {
    if (!term) return true;
    return (
      it.inventory_number.toLowerCase().includes(term) ||
      it.size_value.toLowerCase().includes(term) ||
      (it.category && it.category.name.toLowerCase().includes(term))
    );
  });
  document.getElementById('equipment-tbody').innerHTML = filtered.map((it) => `
    <tr>
      <td class="font-mono"><strong>${escapeHtml(it.inventory_number)}</strong></td>
      <td>${escapeHtml(it.category ? it.category.name : '-')}</td>
      <td>${escapeHtml(it.size_value)}</td>
      <td>${it.manufacture_year}</td>
      <td><span class="wear-badge">${escapeHtml(it.wear_status)}</span></td>
      <td>${getStatePill(it.current_state)}</td>
      <td>${escapeHtml(it.notes || '-')}</td>
      <td class="text-right">
        <button class="btn btn-outline btn-sm" onclick="showItemHistory('${it.id}')">Historie</button>
        <button class="btn btn-secondary btn-sm" onclick="openEditEquipment('${it.id}')">Upravit</button>
        <button class="btn btn-danger-outline btn-sm" onclick="deleteEquipment('${it.id}', '${escapeHtml(it.inventory_number)}')">Smazat</button>
      </td>
    </tr>
  `).join('') || '<tr><td colspan="8" class="text-center">Žádný záznam</td></tr>';
}

async function loadCustomers() {
  const q = document.getElementById('customer-search').value.trim();
  const url = new URL(`${window.location.origin}${API_BASE}/customers`);
  if (q) url.searchParams.append('search', q);
  const res = await fetch(url, { headers: authHeaders() });
  if (!res.ok) return;
  customersList = await res.json();
  document.getElementById('customers-tbody').innerHTML = customersList.map((c) => `
    <tr>
      <td><strong>${escapeHtml(c.first_name)} ${escapeHtml(c.last_name)}</strong></td>
      <td>${escapeHtml(c.phone)}</td>
      <td class="font-mono">${escapeHtml(c.id_card_number)}</td>
      <td>${escapeHtml(c.notes || '-')}</td>
      <td>${c.is_active ? getStatePill('AVAILABLE') : getStatePill('RETIRED')}</td>
    </tr>
  `).join('') || '<tr><td colspan="5" class="text-center">Žádní zákazníci</td></tr>';

  const opts = '<option value="">Vyberte zákazníka...</option>' + customersList.map((c) => `<option value="${c.id}">${escapeHtml(c.first_name)} ${escapeHtml(c.last_name)} (${escapeHtml(c.phone)})</option>`).join('');
  document.getElementById('res-customer-id').innerHTML = opts;
  document.getElementById('rent-customer-id').innerHTML = opts;
}

async function loadReservations() {
  const res = await fetch(`${API_BASE}/reservations`, { headers: authHeaders() });
  if (!res.ok) return;
  reservationsList = await res.json();
  const activeCount = reservationsList.filter((r) => r.status === 'ACTIVE').length;
  const expiredCount = reservationsList.filter((r) => r.status === 'EXPIRED_PENDING_RELEASE').length;
  document.getElementById('metric-reservations').innerText = `${activeCount} (${expiredCount})`;

  document.getElementById('reservations-tbody').innerHTML = reservationsList.map((r) => {
    const itemsDesc = r.items.map((i) => `${i.quantity}x ${escapeHtml(i.category ? i.category.name : '')} (${escapeHtml(i.requested_size)})`).join(', ');
    const canAct = r.status === 'ACTIVE' || r.status === 'EXPIRED_PENDING_RELEASE';
    return `
      <tr>
        <td class="font-mono"><strong>${escapeHtml(r.reservation_number)}</strong></td>
        <td>${escapeHtml(r.customer ? `${r.customer.first_name} ${r.customer.last_name}` : '-')}</td>
        <td>${fmtDate(r.reserved_from)}<br><small>${fmtDate(r.reserved_to)}</small></td>
        <td>${fmtDate(r.hold_until)}</td>
        <td>${itemsDesc}</td>
        <td>${getStatePill(r.status)}</td>
        <td class="text-right">
          ${canAct ? `<button class="btn btn-primary btn-sm" onclick="issueFromReservation('${r.id}')">Vydat</button>` : ''}
          ${r.status === 'EXPIRED_PENDING_RELEASE' ? `<button class="btn btn-secondary btn-sm" onclick="releaseReservation('${r.id}')">Uvolnit</button>` : ''}
          ${canAct ? `<button class="btn btn-danger-outline btn-sm" onclick="cancelReservation('${r.id}')">Zrušit</button>` : ''}
        </td>
      </tr>
    `;
  }).join('') || '<tr><td colspan="7" class="text-center">Žádné rezervace</td></tr>';
}

async function loadRentals() {
  const res = await fetch(`${API_BASE}/rentals`, { headers: authHeaders() });
  if (!res.ok) return;
  rentalsList = await res.json();
  document.getElementById('rentals-tbody').innerHTML = rentalsList.map((r) => {
    const itemsHtml = r.items.map((i) => `${escapeHtml(i.equipment_item ? i.equipment_item.inventory_number : i.equipment_item_id)} (${escapeHtml(i.status)})`).join('<br>');
    const canReturn = r.status === 'OPEN' || r.status === 'PARTIALLY_RETURNED';
    return `
      <tr>
        <td class="font-mono"><strong>${escapeHtml(r.rental_number)}</strong></td>
        <td>${escapeHtml(r.customer ? `${r.customer.first_name} ${r.customer.last_name}` : '-')}</td>
        <td>${fmtDate(r.rented_from)}<br><small>do ${fmtDate(r.expected_return_at)}</small></td>
        <td>${itemsHtml}</td>
        <td><strong>${r.final_total_price} Kč</strong><br><small>Kauce: ${r.deposit_amount} Kč (${escapeHtml(r.deposit_status)})</small></td>
        <td>${getStatePill(r.status)}</td>
        <td class="text-right">
          ${canReturn ? `<button class="btn btn-primary btn-sm" onclick="openReturnModal('${r.id}')">Vrátit</button>` : ''}
          <button class="btn btn-secondary btn-sm" onclick="showContract('${r.id}')">Smlouva</button>
        </td>
      </tr>
    `;
  }).join('') || '<tr><td colspan="7" class="text-center">Žádné výpůjčky</td></tr>';
}

async function loadServices() {
  const res = await fetch(`${API_BASE}/services`, { headers: authHeaders() });
  if (!res.ok) return;
  servicesList = await res.json();
  document.getElementById('services-tbody').innerHTML = servicesList.map((s) => `
    <tr>
      <td class="font-mono"><strong>${escapeHtml(s.equipment_item ? s.equipment_item.inventory_number : s.equipment_item_id)}</strong></td>
      <td>${escapeHtml(s.service_type)}</td>
      <td>${fmtDate(s.started_at)}</td>
      <td>${getStatePill(s.status)}</td>
      <td>${escapeHtml(s.description || '-')}</td>
      <td>${s.cost} Kč</td>
      <td class="text-right">
        ${s.status !== 'COMPLETED' ? `<button class="btn btn-primary btn-sm" onclick="completeService('${s.id}')">Dokončit</button>` : '-'}
      </td>
    </tr>
  `).join('') || '<tr><td colspan="7" class="text-center">Žádné záznamy</td></tr>';
}

async function loadPricing() {
  const res = await fetch(`${API_BASE}/pricing`, { headers: authHeaders() });
  if (!res.ok) return;
  pricingList = await res.json();
  document.getElementById('pricing-tbody').innerHTML = pricingList.map((p) => `
    <tr>
      <td><strong>${escapeHtml(p.category ? p.category.name : p.category_id)}</strong></td>
      <td>${p.min_days}–${p.max_days ?? '∞'} dní</td>
      <td><strong>${p.daily_rate} Kč / den</strong></td>
      <td>${p.late_penalty_per_day} Kč / den</td>
      <td>${fmtDate(p.valid_from)}</td>
    </tr>
  `).join('');
}

async function loadDispatchAndReports() {
  const [dispRes, repRes] = await Promise.all([
    fetch(`${API_BASE}/equipment/dispatch-board`, { headers: authHeaders() }),
    fetch(`${API_BASE}/reports/summary`, { headers: authHeaders() }),
  ]);
  if (dispRes.ok) {
    dispatchData = await dispRes.json();
    document.getElementById('metric-available').innerText = dispatchData.free_physical_items;
    document.getElementById('dispatch-subtitle').innerText = `Volných fyzických kusů nyní: ${dispatchData.free_physical_items} z ${dispatchData.total_items}`;
    document.getElementById('dispatch-tbody').innerHTML = dispatchData.items.map((it) => `
      <tr>
        <td class="font-mono"><strong>${escapeHtml(it.inventory_number)}</strong></td>
        <td>${escapeHtml(it.category_name)}</td>
        <td>${escapeHtml(it.size_value)}</td>
        <td><span class="wear-badge">${escapeHtml(it.wear_status)}</span></td>
        <td>${getStatePill(it.current_state)}</td>
        <td>${it.is_free_for_dispatch ? '<span class="status-pill status-available"><span class="status-dot"></span>Volné ihned</span>' : `<span class="status-pill status-danger"><span class="status-dot"></span>${escapeHtml(it.conflicts[0] || 'Obsazeno')}</span>`}</td>
      </tr>
    `).join('');
  }
  if (repRes.ok) {
    const rep = await repRes.json();
    document.getElementById('metric-out').innerText = rep.currently_out_count;
    document.getElementById('metric-overdue-service').innerText = `${rep.overdue_count} / ${rep.in_service_count}`;
    document.getElementById('report-out-tbody').innerHTML = rep.currently_out.map((row) => `
      <tr>
        <td class="font-mono">${escapeHtml(row.rental_number)}</td>
        <td>${escapeHtml(row.customer_name)} (${escapeHtml(row.customer_phone)})</td>
        <td class="font-mono">${escapeHtml(row.inventory_number)}</td>
        <td>${fmtDate(row.expected_returned_at)}</td>
        <td>${row.is_overdue ? `<span class="status-pill status-danger">${row.overdue_days} dní po termínu</span>` : 'V termínu'}</td>
        <td><strong>${row.accrued_penalty} Kč</strong></td>
      </tr>
    `).join('') || '<tr><td colspan="6" class="text-center">Nic není půjčeno</td></tr>';

    document.getElementById('report-util-tbody').innerHTML = rep.utilization.map((u) => `
      <tr>
        <td class="font-mono"><strong>${escapeHtml(u.inventory_number)}</strong></td>
        <td>${escapeHtml(u.category_name)}</td>
        <td>${escapeHtml(u.size_value)}</td>
        <td><strong>${u.rental_count}×</strong></td>
        <td>${u.total_billable_days} dní</td>
        <td>${u.total_revenue} Kč</td>
        <td>${u.damage_count}</td>
      </tr>
    `).join('');
  }
}

// --- Filters & Refresh ---
document.getElementById('filter-search').addEventListener('input', renderEquipmentTable);
document.getElementById('filter-category').addEventListener('change', loadEquipment);
document.getElementById('filter-state').addEventListener('change', loadEquipment);
document.getElementById('customer-search').addEventListener('input', loadCustomers);
document.getElementById('btn-refresh-all').addEventListener('click', loadAllData);

// --- Equipment & Category CRUD ---
document.getElementById('btn-open-equipment-modal').addEventListener('click', () => {
  document.getElementById('modal-equipment-title').innerText = 'Zaevidovat nové vybavení';
  document.getElementById('eq-edit-id').value = '';
  document.getElementById('equipment-form').reset();
  document.getElementById('equipment-modal').classList.remove('hidden');
});
window.openEditEquipment = function(id) {
  const it = equipmentList.find((x) => x.id === id);
  if (!it) return;
  document.getElementById('modal-equipment-title').innerText = `Upravit ${it.inventory_number}`;
  document.getElementById('eq-edit-id').value = it.id;
  document.getElementById('eq-inventory-number').value = it.inventory_number;
  document.getElementById('eq-category-id').value = it.category_id;
  document.getElementById('eq-size-value').value = it.size_value;
  document.getElementById('eq-manufacture-year').value = it.manufacture_year;
  document.getElementById('eq-wear-status').value = it.wear_status;
  document.getElementById('eq-current-state').value = it.current_state;
  document.getElementById('eq-notes').value = it.notes || '';
  syncAllSearchableSelects();
  document.getElementById('equipment-modal').classList.remove('hidden');
};
document.getElementById('equipment-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const id = document.getElementById('eq-edit-id').value;
  const payload = {
    inventory_number: document.getElementById('eq-inventory-number').value.trim(),
    category_id: document.getElementById('eq-category-id').value,
    size_value: document.getElementById('eq-size-value').value.trim(),
    manufacture_year: parseInt(document.getElementById('eq-manufacture-year').value, 10),
    wear_status: document.getElementById('eq-wear-status').value,
    current_state: document.getElementById('eq-current-state').value,
    notes: document.getElementById('eq-notes').value.trim(),
  };
  const res = await fetch(id ? `${API_BASE}/equipment/${id}` : `${API_BASE}/equipment`, {
    method: id ? 'PUT' : 'POST',
    headers: authHeaders(),
    body: JSON.stringify(payload),
  });
  if (res.ok) {
    closeModal('equipment-modal');
    showToast('Vybavení uloženo.', 'success');
    loadAllData();
  } else {
    const err = await res.json();
    showToast(err.detail || 'Chyba uložení.', 'error');
  }
});
window.deleteEquipment = async function(id, inv) {
  if (!confirm(`Smazat kus ${inv}?`)) return;
  const res = await fetch(`${API_BASE}/equipment/${id}`, { method: 'DELETE', headers: authHeaders() });
  if (res.ok) {
    showToast('Kus smazán.', 'success');
    loadAllData();
  } else {
    const err = await res.json();
    showToast(err.detail || 'Nelze smazat.', 'error');
  }
};

window.showItemHistory = async function(id) {
  const res = await fetch(`${API_BASE}/equipment/${id}/history`, { headers: authHeaders() });
  if (!res.ok) return;
  const data = await res.json();
  document.getElementById('btn-print-contract').classList.add('hidden');
  document.getElementById('info-modal-title').innerText = `Historie kusu ${data.item.inventory_number}`;
  document.getElementById('info-modal-body').innerHTML = `
    <h4>Výpůjčky (${data.rental_history.length})</h4>
    <ul>${data.rental_history.map((r) => `<li><strong>${escapeHtml(r.rental_number)}</strong> – ${escapeHtml(r.customer_name)} (${fmtDate(r.picked_up_at)} → ${fmtDate(r.actual_returned_at || r.expected_returned_at)}) [${escapeHtml(r.status)}] ${r.damage_description ? `⚠ ${escapeHtml(r.damage_description)}` : ''}</li>`).join('') || '<li>Bez výpůjček</li>'}</ul>
    <h4 style="margin-top:1rem;">Servisní zásahy (${data.service_history.length})</h4>
    <ul>${data.service_history.map((s) => `<li>${escapeHtml(s.service_type)} [${escapeHtml(s.status)}] – ${fmtDate(s.started_at)} (${escapeHtml(s.description)})</li>`).join('') || '<li>Bez servisu</li>'}</ul>
  `;
  document.getElementById('info-modal').classList.remove('hidden');
};

document.getElementById('btn-open-category-modal').addEventListener('click', () => document.getElementById('category-modal').classList.remove('hidden'));
document.getElementById('category-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const res = await fetch(`${API_BASE}/categories`, {
    method: 'POST',
    headers: authHeaders(),
    body: JSON.stringify({
      code: document.getElementById('cat-code').value.trim(),
      name: document.getElementById('cat-name').value.trim(),
      description: document.getElementById('cat-description').value.trim(),
    }),
  });
  if (res.ok) {
    closeModal('category-modal');
    showToast('Kategorie vytvořena.', 'success');
    loadAllData();
  } else {
    const err = await res.json();
    showToast(err.detail || 'Chyba.', 'error');
  }
});

// --- Customer ---
document.getElementById('btn-open-customer-modal').addEventListener('click', () => document.getElementById('customer-modal').classList.remove('hidden'));
document.getElementById('customer-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const res = await fetch(`${API_BASE}/customers`, {
    method: 'POST',
    headers: authHeaders(),
    body: JSON.stringify({
      first_name: document.getElementById('cust-first').value.trim(),
      last_name: document.getElementById('cust-last').value.trim(),
      phone: document.getElementById('cust-phone').value.trim(),
      id_card_number: document.getElementById('cust-idcard').value.trim(),
      notes: document.getElementById('cust-notes').value.trim(),
    }),
  });
  if (res.ok) {
    closeModal('customer-modal');
    document.getElementById('customer-form').reset();
    showToast('Zákazník uložen.', 'success');
    loadCustomers();
  } else {
    const err = await res.json();
    showToast(err.detail || 'Chyba.', 'error');
  }
});

// --- Reservations ---
function openReservationModal() {
  const [s, e] = defaultDateRange();
  document.getElementById('res-from').value = s;
  document.getElementById('res-to').value = e;
  document.getElementById('reservation-modal').classList.remove('hidden');
}
document.getElementById('btn-open-reservation-modal').addEventListener('click', openReservationModal);
document.getElementById('btn-quick-reservation').addEventListener('click', openReservationModal);

document.getElementById('reservation-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const payload = {
    customer_id: document.getElementById('res-customer-id').value,
    reserved_from: document.getElementById('res-from').value,
    reserved_to: document.getElementById('res-to').value,
    notes: document.getElementById('res-notes').value.trim(),
    items: [{
      category_id: document.getElementById('res-category-id').value,
      requested_size: document.getElementById('res-size').value.trim(),
      size_tolerance: parseFloat(document.getElementById('res-tolerance').value || '0'),
      quantity: parseInt(document.getElementById('res-qty').value || '1', 10),
    }],
  };
  const res = await fetch(`${API_BASE}/reservations`, { method: 'POST', headers: authHeaders(), body: JSON.stringify(payload) });
  if (res.ok) {
    closeModal('reservation-modal');
    showToast('Rezervace vytvořena bez overbookingu.', 'success');
    loadAllData();
  } else {
    const err = await res.json();
    showToast(err.detail || 'Rezervace selhala.', 'error');
  }
});

document.getElementById('btn-refresh-expirations').addEventListener('click', async () => {
  const res = await fetch(`${API_BASE}/reservations/refresh-expirations`, { method: 'POST', headers: authHeaders() });
  if (res.ok) {
    const d = await res.json();
    showToast(`Zkontrolováno: ${d.expired_marked} nově expirovaných.`, 'info');
    loadReservations();
  }
});

window.releaseReservation = async function(id) {
  const res = await fetch(`${API_BASE}/reservations/${id}/release`, { method: 'POST', headers: authHeaders() });
  if (res.ok) {
    showToast('Kapacita rezervace uvolněna pro frontu.', 'success');
    loadAllData();
  }
};

window.cancelReservation = async function(id) {
  const res = await fetch(`${API_BASE}/reservations/${id}/cancel`, { method: 'POST', headers: authHeaders() });
  if (res.ok) {
    showToast('Rezervace zrušena.', 'info');
    loadAllData();
  }
};

// --- Rentals & Convert from Reservation ---
function populateRentalChecklist(preselectIds = []) {
  const container = document.getElementById('rent-items-checklist');
  container.innerHTML = equipmentList
    .filter((i) => i.current_state === 'AVAILABLE' || preselectIds.includes(i.id))
    .map((i) => `
      <label class="checkbox-row">
        <input type="checkbox" name="rent-eq-id" value="${i.id}" ${preselectIds.includes(i.id) ? 'checked' : ''}>
        <span class="font-mono">${escapeHtml(i.inventory_number)}</span> – ${escapeHtml(i.category ? i.category.name : '')} (${escapeHtml(i.size_value)}, ${escapeHtml(i.wear_status)})
      </label>
    `).join('');
}

function openRentalModal(reservation = null, suggestedIds = []) {
  const [s, e] = defaultDateRange();
  document.getElementById('rent-reservation-id').value = reservation ? reservation.id : '';
  document.getElementById('rental-modal-title').innerText = reservation ? `Výdej z rezervace ${reservation.reservation_number}` : 'Nová výpůjčka';
  document.getElementById('rent-customer-id').value = reservation ? reservation.customer_id : '';
  document.getElementById('rent-from').value = reservation ? reservation.reserved_from.slice(0, 16) : s;
  document.getElementById('rent-to').value = reservation ? reservation.reserved_to.slice(0, 16) : e;
  populateRentalChecklist(suggestedIds);
  syncAllSearchableSelects();
  document.getElementById('rental-modal').classList.remove('hidden');
}

document.getElementById('btn-open-rental-modal').addEventListener('click', () => openRentalModal());
document.getElementById('btn-quick-rental').addEventListener('click', () => openRentalModal());

window.issueFromReservation = async function(resId) {
  const reservation = reservationsList.find((r) => r.id === resId);
  const sugRes = await fetch(`${API_BASE}/reservations/${resId}/suggested-items`, { headers: authHeaders() });
  let suggestedIds = [];
  if (sugRes.ok) {
    const sug = await sugRes.json();
    suggestedIds = sug.flatMap((line) => line.suggested_items.map((it) => it.id));
  }
  openRentalModal(reservation, suggestedIds);
};

document.getElementById('rental-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const checked = Array.from(document.querySelectorAll('input[name="rent-eq-id"]:checked')).map((el) => el.value);
  if (!checked.length) {
    showToast('Vyberte alespoň jeden kus vybavení.', 'error');
    return;
  }
  const resId = document.getElementById('rent-reservation-id').value || null;
  const payload = {
    customer_id: document.getElementById('rent-customer-id').value,
    rented_from: document.getElementById('rent-from').value,
    expected_return_at: document.getElementById('rent-to').value,
    equipment_item_ids: checked,
    reservation_id: resId,
    deposit_amount: parseFloat(document.getElementById('rent-deposit').value || '0'),
    discount_amount: parseFloat(document.getElementById('rent-discount').value || '0'),
    notes: document.getElementById('rent-notes').value.trim(),
  };
  const res = await fetch(`${API_BASE}/rentals`, { method: 'POST', headers: authHeaders(), body: JSON.stringify(payload) });
  if (res.ok) {
    closeModal('rental-modal');
    showToast('Výpůjčka založena.', 'success');
    loadAllData();
  } else {
    const err = await res.json();
    showToast(err.detail || 'Výdej selhal.', 'error');
  }
});

// --- Partial Return & Damage ---
window.openReturnModal = function(rentalId) {
  const rental = rentalsList.find((r) => r.id === rentalId);
  if (!rental) return;
  document.getElementById('return-rental-id').value = rental.id;
  document.getElementById('return-modal-title').innerText = `Vrácení položek – ${rental.rental_number}`;
  const issued = rental.items.filter((i) => i.status === 'ISSUED');
  document.getElementById('return-items-container').innerHTML = issued.map((ri) => `
    <div style="border: 1px solid var(--border-subtle); padding: 0.85rem; border-radius: 8px; margin-bottom: 0.75rem;">
      <label class="checkbox-row">
        <input type="checkbox" class="ret-check" data-ri-id="${ri.id}" checked>
        <strong>${escapeHtml(ri.equipment_item ? ri.equipment_item.inventory_number : ri.equipment_item_id)}</strong>
        (${escapeHtml(ri.equipment_item ? ri.equipment_item.size_value : '')}) – plán. vrácení ${fmtDate(ri.expected_returned_at)}
      </label>
      <div class="form-row" style="margin-top: 0.5rem;">
        <div class="form-group flex-1">
          <label>Poškození?</label>
          <select class="form-select ret-dmg-sev" data-ri-id="${ri.id}">
            <option value="">Bez poškození</option>
            <option value="MINOR">MINOR (drobné)</option>
            <option value="MODERATE">MODERATE (střední)</option>
            <option value="SEVERE">SEVERE (vážné)</option>
          </select>
        </div>
        <div class="form-group flex-1">
          <label>Náhrada škody (Kč)</label>
          <input type="number" class="form-input ret-dmg-fee" data-ri-id="${ri.id}" value="0">
        </div>
        <div class="form-group flex-1">
          <label>Popis škody</label>
          <input type="text" class="form-input ret-dmg-desc" data-ri-id="${ri.id}" placeholder="volitelné">
        </div>
      </div>
    </div>
  `).join('');
  document.getElementById('return-modal').classList.remove('hidden');
  initSearchableSelects(document.getElementById('return-items-container'));
};

document.getElementById('return-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const rentalId = document.getElementById('return-rental-id').value;
  const items = [];
  document.querySelectorAll('.ret-check:checked').forEach((chk) => {
    const riId = chk.dataset.riId;
    const sev = document.querySelector(`.ret-dmg-sev[data-ri-id="${riId}"]`).value;
    const fee = parseFloat(document.querySelector(`.ret-dmg-fee[data-ri-id="${riId}"]`).value || '0');
    const desc = document.querySelector(`.ret-dmg-desc[data-ri-id="${riId}"]`).value.trim();
    items.push({
      rental_item_id: riId,
      damage: sev ? { description: desc || 'Poškození při vrácení', severity: sev, damage_fee: fee, service_type: 'GENERAL_MAINTENANCE' } : null,
    });
  });
  if (!items.length) {
    showToast('Vyberte alespoň jednu položku k vrácení.', 'error');
    return;
  }
  const res = await fetch(`${API_BASE}/rentals/${rentalId}/return`, {
    method: 'POST',
    headers: authHeaders(),
    body: JSON.stringify({ items }),
  });
  if (res.ok) {
    closeModal('return-modal');
    showToast('Vrácení zaevidováno.', 'success');
    loadAllData();
  } else {
    const err = await res.json();
    showToast(err.detail || 'Vrácení selhalo.', 'error');
  }
});

// --- Printable Contract ---
window.showContract = async function(rentalId) {
  const res = await fetch(`${API_BASE}/rentals/${rentalId}/contract`, { headers: authHeaders() });
  if (!res.ok) return;
  const c = await res.json();
  document.getElementById('info-modal-title').innerText = `Smlouva o výpůjčce ${c.rental_number}`;
  document.getElementById('btn-print-contract').classList.remove('hidden');
  document.getElementById('info-modal-body').innerHTML = `
    <div id="contract-printable" class="contract-box">
      <h3>HORY A VODA – Smlouva o výpůjčce č. ${escapeHtml(c.rental_number)}</h3>
      <p><strong>Zákazník:</strong> ${escapeHtml(c.customer.full_name)} | Tel: ${escapeHtml(c.customer.phone)} | Doklad: ${escapeHtml(c.customer.id_card_number)}</p>
      <p><strong>Termín:</strong> ${fmtDate(c.rented_from)} – ${fmtDate(c.expected_return_at)} (účtováno ${c.billable_days} dnů)</p>
      <table>
        <thead><tr><th>Inv. č.</th><th>Kategorie</th><th>Velikost</th><th>Sazba/den</th><th>Cena</th><th>Stav</th></tr></thead>
        <tbody>
          ${c.items.map((it) => `<tr><td>${escapeHtml(it.inventory_number)}</td><td>${escapeHtml(it.category)}</td><td>${escapeHtml(it.size_value)}</td><td>${it.daily_rate_snapshot} Kč</td><td>${it.item_price_snapshot} Kč</td><td>${escapeHtml(it.status)}</td></tr>`).join('')}
        </tbody>
      </table>
      <p><strong>Základní cena:</strong> ${c.base_price} Kč | <strong>Sleva:</strong> ${c.discount_amount} Kč | <strong>Penále:</strong> ${c.total_penalty} Kč | <strong>Škoda:</strong> ${c.total_damage_fee} Kč</p>
      <p><strong>Celkem k úhradě: ${c.final_total_price} Kč</strong> | Kauce (hotově): ${c.deposit_amount} Kč (${escapeHtml(c.deposit_status)}, vráceno ${c.deposit_refunded_amount} Kč)</p>
      <p style="margin-top: 2rem;">Podpis zákazníka: ________________________ &nbsp;&nbsp;&nbsp; Podpis obsluhy: ________________________</p>
    </div>
  `;
  document.getElementById('info-modal').classList.remove('hidden');
};

// --- Services ---
document.getElementById('btn-open-service-modal').addEventListener('click', () => document.getElementById('service-modal').classList.remove('hidden'));
document.getElementById('service-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const res = await fetch(`${API_BASE}/services`, {
    method: 'POST',
    headers: authHeaders(),
    body: JSON.stringify({
      equipment_item_id: document.getElementById('srv-item-id').value,
      service_type: document.getElementById('srv-type').value,
      status: 'IN_PROGRESS',
      description: document.getElementById('srv-desc').value.trim(),
      cost: parseFloat(document.getElementById('srv-cost').value || '0'),
    }),
  });
  if (res.ok) {
    closeModal('service-modal');
    showToast('Kus odeslán do servisu.', 'success');
    loadAllData();
  } else {
    const err = await res.json();
    showToast(err.detail || 'Nelze odeslat do servisu.', 'error');
  }
});

window.completeService = async function(id) {
  const res = await fetch(`${API_BASE}/services/${id}/complete`, {
    method: 'POST',
    headers: authHeaders(),
    body: JSON.stringify({}),
  });
  if (res.ok) {
    showToast('Servis dokončen, kus je opět volný.', 'success');
    loadAllData();
  }
};

// --- Pricing ---
document.getElementById('btn-open-pricing-modal').addEventListener('click', () => document.getElementById('pricing-modal').classList.remove('hidden'));
document.getElementById('pricing-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const maxVal = document.getElementById('pr-max-days').value.trim();
  const res = await fetch(`${API_BASE}/pricing`, {
    method: 'POST',
    headers: authHeaders(),
    body: JSON.stringify({
      category_id: document.getElementById('pr-category-id').value,
      min_days: parseInt(document.getElementById('pr-min-days').value, 10),
      max_days: maxVal ? parseInt(maxVal, 10) : null,
      daily_rate: parseFloat(document.getElementById('pr-rate').value),
      late_penalty_per_day: parseFloat(document.getElementById('pr-penalty').value),
    }),
  });
  if (res.ok) {
    closeModal('pricing-modal');
    showToast('Nová sazba uložena (staré smlouvy zůstávají beze změny).', 'success');
    loadPricing();
  } else {
    const err = await res.json();
    showToast(err.detail || 'Chyba.', 'error');
  }
});

// --- Searchable Dropdowns (pro všechny select.form-select) ---
function normalizeSearchText(str) {
  return String(str || '')
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '');
}

function closeAllSearchableSelects(exceptMenu = null) {
  document.querySelectorAll('.ss-menu').forEach((menu) => {
    if (menu !== exceptMenu) menu.classList.add('hidden');
  });
}

function enhanceSearchableSelect(selectEl) {
  if (!selectEl || selectEl.dataset.ssEnhanced === '1') return;
  selectEl.dataset.ssEnhanced = '1';

  const wrapper = document.createElement('div');
  wrapper.className = 'ss-wrapper';
  selectEl.parentNode.insertBefore(wrapper, selectEl);
  wrapper.appendChild(selectEl);
  selectEl.classList.add('ss-native');

  const trigger = document.createElement('button');
  trigger.type = 'button';
  trigger.className = 'ss-trigger form-select';
  trigger.innerHTML = '<span class="ss-trigger-label"></span><span class="ss-caret">▾</span>';
  const labelEl = trigger.querySelector('.ss-trigger-label');

  const menu = document.createElement('div');
  menu.className = 'ss-menu hidden';

  const searchInput = document.createElement('input');
  searchInput.type = 'text';
  searchInput.className = 'ss-search form-input';
  searchInput.placeholder = 'Hledat...';
  searchInput.autocomplete = 'off';

  const optionsBox = document.createElement('div');
  optionsBox.className = 'ss-options';

  menu.appendChild(searchInput);
  menu.appendChild(optionsBox);
  wrapper.appendChild(trigger);
  wrapper.appendChild(menu);

  function renderOptions() {
    const query = normalizeSearchText(searchInput.value.trim());
    const opts = Array.from(selectEl.options);
    const filtered = opts.filter((opt) => !query || normalizeSearchText(opt.textContent).includes(query));

    if (!filtered.length) {
      optionsBox.innerHTML = '<div class="ss-empty">Nic nenalezeno</div>';
      return;
    }

    optionsBox.innerHTML = '';
    filtered.forEach((opt) => {
      const div = document.createElement('div');
      div.className = 'ss-option' + (opt.value === selectEl.value ? ' active' : '');
      div.textContent = opt.textContent;
      div.addEventListener('click', () => {
        selectEl.value = opt.value;
        selectEl.dispatchEvent(new Event('change', { bubbles: true }));
        syncLabel();
        menu.classList.add('hidden');
      });
      optionsBox.appendChild(div);
    });
  }

  function syncLabel() {
    const selected = selectEl.options[selectEl.selectedIndex];
    labelEl.textContent = selected ? selected.textContent : 'Vyberte...';
  }

  trigger.addEventListener('click', (e) => {
    e.stopPropagation();
    const isHidden = menu.classList.contains('hidden');
    closeAllSearchableSelects(menu);
    if (isHidden) {
      searchInput.value = '';
      renderOptions();
      menu.classList.remove('hidden');
      setTimeout(() => searchInput.focus(), 0);
    } else {
      menu.classList.add('hidden');
    }
  });

  searchInput.addEventListener('input', renderOptions);
  searchInput.addEventListener('click', (e) => e.stopPropagation());
  searchInput.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      menu.classList.add('hidden');
      trigger.focus();
    } else if (e.key === 'Enter') {
      e.preventDefault();
      const first = optionsBox.querySelector('.ss-option');
      if (first) first.click();
    }
  });

  selectEl.addEventListener('change', syncLabel);
  selectEl._ssSync = () => {
    syncLabel();
    if (!menu.classList.contains('hidden')) renderOptions();
  };

  const observer = new MutationObserver(() => syncLabel());
  observer.observe(selectEl, { childList: true, subtree: true });

  syncLabel();
}

function initSearchableSelects(root = document) {
  root.querySelectorAll('select.form-select').forEach(enhanceSearchableSelect);
}

function syncAllSearchableSelects() {
  document.querySelectorAll('select.form-select').forEach((sel) => {
    if (typeof sel._ssSync === 'function') sel._ssSync();
  });
}

document.addEventListener('click', () => closeAllSearchableSelects());
document.addEventListener('reset', () => setTimeout(syncAllSearchableSelects, 0));

initSearchableSelects();
checkAuth();
