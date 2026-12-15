"use client";

import React, { useState, useEffect } from "react";
import {
  ShoppingCart,
  Check,
  Plus,
  ListChecks,
} from "lucide-react";
import { apiRequest } from "@/lib/api";

interface GroceryItem {
  id: string;
  list_id: string;
  item_name: string;
  quantity?: number | string | null;
  unit?: string | null;
  category?: string | null;
  is_purchased: boolean;
  sort_order?: number;
}

interface GroceryList {
  id: string;
  user_id: string;
  name: string;
  source: string;
  source_id?: string | null;
  is_completed: boolean;
  items: GroceryItem[];
  created_at: string;
  updated_at: string;
}

export default function GroceryPage() {
  const [lists, setLists] = useState<GroceryList[]>([]);
  const [selectedListId, setSelectedListId] = useState<string | null>(null);
  const [newListName, setNewListName] = useState("");
  const [creating, setCreating] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchGroceryLists = async () => {
    setError(null);
    try {
      const data = await apiRequest("/grocery-lists");
      const fetched: GroceryList[] = Array.isArray(data) ? data : [];
      setLists(fetched);
      if (fetched.length > 0 && !fetched.some((l) => l.id === selectedListId)) {
        setSelectedListId(fetched[0].id);
      }
    } catch (err: any) {
      console.error(err);
      setError(err?.message || "Failed to load grocery lists.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchGroceryLists();
  }, []);

  const activeList = lists.find((l) => l.id === selectedListId) || lists[0] || null;

  const handleCreateList = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = newListName.trim();
    if (!trimmed) return;
    setCreating(true);
    setError(null);
    try {
      const created: GroceryList = await apiRequest("/grocery-lists", {
        method: "POST",
        body: JSON.stringify({
          name: trimmed,
          source: "manual",
          items: [],
        }),
      });
      setLists((prev) => [created, ...prev]);
      setSelectedListId(created.id);
      setNewListName("");
    } catch (err: any) {
      setError(err?.message || "Failed to create grocery list.");
    } finally {
      setCreating(false);
    }
  };

  const handleToggleItem = async (itemId: string) => {
    if (!activeList) return;
    try {
      const updated: GroceryItem = await apiRequest(`/grocery-items/${itemId}`, {
        method: "PATCH",
      });
      setLists((prev) =>
        prev.map((list) =>
          list.id !== activeList.id
            ? list
            : {
                ...list,
                items: list.items.map((it) =>
                  it.id === itemId ? { ...it, is_purchased: updated.is_purchased } : it
                ),
              }
        )
      );
    } catch {
      setError("Failed to update item status.");
    }
  };

  const categories =
    activeList?.items?.reduce((acc: Record<string, GroceryItem[]>, it) => {
      const cat = it.category || "General";
      if (!acc[cat]) acc[cat] = [];
      acc[cat].push(it);
      return acc;
    }, {}) || {};

  return (
    <div className="max-w-5xl mx-auto px-4 py-10 space-y-8">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 pb-6 border-b border-[#F2E6E2]">
        <div>
          <span className="text-xs font-bold uppercase tracking-wider text-[#059669]">
            Manual Grocery Management
          </span>
          <h1 className="text-3xl font-black text-[#0F172A] tracking-tight">
            Grocery Lists
          </h1>
          <p className="text-sm text-stone-600 mt-1">
            Organize manual shopping lists and meal plan ingredients by category.
          </p>
        </div>

        {/* Create Manual List */}
        <form onSubmit={handleCreateList} className="flex items-center gap-2">
          <input
            type="text"
            value={newListName}
            onChange={(e) => setNewListName(e.target.value)}
            placeholder="New grocery list name..."
            className="px-3.5 py-2 rounded-xl border border-stone-200 bg-white text-xs text-stone-800 focus:outline-none focus:border-[#9A3412]"
          />
          <button
            type="submit"
            disabled={creating || !newListName.trim()}
            className="px-4 py-2 rounded-xl bg-[#9A3412] text-white text-xs font-bold hover:bg-[#802B0F] disabled:opacity-50 flex items-center gap-1.5"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>{creating ? "Creating..." : "New List"}</span>
          </button>
        </form>
      </div>

      {error && (
        <div className="p-3.5 rounded-2xl bg-red-50 border border-red-200 text-xs font-medium text-red-700">
          {error}
        </div>
      )}

      {/* List Switcher */}
      {lists.length > 1 && (
        <div className="flex flex-wrap items-center gap-2">
          {lists.map((list) => (
            <button
              key={list.id}
              onClick={() => setSelectedListId(list.id)}
              className={`px-3.5 py-1.5 rounded-xl text-xs font-bold border transition-colors flex items-center gap-1.5 ${
                activeList?.id === list.id
                  ? "bg-[#9A3412] text-white border-[#9A3412]"
                  : "bg-white text-stone-700 border-stone-200 hover:bg-stone-50"
              }`}
            >
              <ListChecks className="w-3.5 h-3.5" />
              <span>{list.name}</span>
              <span className="opacity-75">({list.items?.length ?? 0})</span>
            </button>
          ))}
        </div>
      )}

      {loading ? (
        <div className="text-center py-20 text-stone-400 font-medium">
          Loading grocery lists...
        </div>
      ) : !activeList || activeList.items?.length === 0 ? (
        <div className="text-center py-20 bg-white rounded-3xl border border-[#F2E6E2] space-y-4">
          <ShoppingCart className="w-12 h-12 text-stone-300 mx-auto" />
          <div className="space-y-1">
            <h3 className="font-bold text-stone-800 text-lg">
              {activeList ? `${activeList.name} is Empty` : "No Grocery Lists Yet"}
            </h3>
            <p className="text-xs text-stone-500 max-w-sm mx-auto">
              Plan meals in your meal planner or create a manual grocery list above to track items by category.
            </p>
          </div>
          <a
            href="/meal-planner"
            className="inline-block px-5 py-2.5 rounded-xl bg-[#9A3412] text-white font-bold text-xs hover:bg-[#802B0F]"
          >
            Go to Meal Planner
          </a>
        </div>
      ) : (
        <div className="space-y-8">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {Object.entries(categories).map(([catName, items]) => (
              <div
                key={catName}
                className="bg-white rounded-3xl p-6 border border-[#F2E6E2] shadow-sm space-y-4"
              >
                <div className="flex items-center justify-between border-b border-stone-100 pb-2">
                  <h3 className="font-black text-sm uppercase tracking-wider text-[#0F172A]">
                    {catName}
                  </h3>
                  <span className="text-xs font-semibold text-stone-400">
                    {items.
cd ~/FINAL_EPICHO && \
cat backend/app/api/v1/endpoints/subscriptions.py && \
echo "=== SUBSCRIPTION SERVICE ===" && \
cat backend/app/services/subscription_service.py
cat <<'EOF' > ~/FINAL_EPICHO/frontend/src/app/grocery/page.tsx
"use client";

import React, { useState, useEffect } from "react";
import {
  ShoppingCart,
  Check,
  Plus,
  ListChecks,
} from "lucide-react";
import { apiRequest } from "@/lib/api";

interface GroceryItem {
  id: string;
  list_id: string;
  item_name: string;
  quantity?: number | string | null;
  unit?: string | null;
  category?: string | null;
  is_purchased: boolean;
  sort_order?: number;
}

interface GroceryList {
  id: string;
  user_id: string;
  name: string;
  source: string;
  source_id?: string | null;
  is_completed: boolean;
  items: GroceryItem[];
  created_at: string;
  updated_at: string;
}

export default function GroceryPage() {
  const [lists, setLists] = useState<GroceryList[]>([]);
  const [selectedListId, setSelectedListId] = useState<string | null>(null);
  const [newListName, setNewListName] = useState("");
  const [creating, setCreating] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchGroceryLists = async () => {
    setError(null);
    try {
      const data = await apiRequest("/grocery-lists");
      const fetched: GroceryList[] = Array.isArray(data) ? data : [];
      setLists(fetched);
      if (fetched.length > 0 && !fetched.some((l) => l.id === selectedListId)) {
        setSelectedListId(fetched[0].id);
      }
    } catch (err: any) {
      console.error(err);
      setError(err?.message || "Failed to load grocery lists.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchGroceryLists();
  }, []);

  const activeList = lists.find((l) => l.id === selectedListId) || lists[0] || null;

  const handleCreateList = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = newListName.trim();
    if (!trimmed) return;
    setCreating(true);
    setError(null);
    try {
      const created: GroceryList = await apiRequest("/grocery-lists", {
        method: "POST",
        body: JSON.stringify({
          name: trimmed,
          source: "manual",
          items: [],
        }),
      });
      setLists((prev) => [created, ...prev]);
      setSelectedListId(created.id);
      setNewListName("");
    } catch (err: any) {
      setError(err?.message || "Failed to create grocery list.");
    } finally {
      setCreating(false);
    }
  };

  const handleToggleItem = async (itemId: string) => {
    if (!activeList) return;
    try {
      const updated: GroceryItem = await apiRequest(`/grocery-items/${itemId}`, {
        method: "PATCH",
      });
      setLists((prev) =>
        prev.map((list) =>
          list.id !== activeList.id
            ? list
            : {
                ...list,
                items: list.items.map((it) =>
                  it.id === itemId ? { ...it, is_purchased: updated.is_purchased } : it
                ),
              }
        )
      );
    } catch {
      setError("Failed to update item status.");
    }
  };

  const categories =
    activeList?.items?.reduce((acc: Record<string, GroceryItem[]>, it) => {
      const cat = it.category || "General";
      if (!acc[cat]) acc[cat] = [];
      acc[cat].push(it);
      return acc;
    }, {}) || {};

  return (
    <div className="max-w-5xl mx-auto px-4 py-10 space-y-8">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 pb-6 border-b border-[#F2E6E2]">
        <div>
          <span className="text-xs font-bold uppercase tracking-wider text-[#059669]">
            Manual Grocery Management
          </span>
          <h1 className="text-3xl font-black text-[#0F172A] tracking-tight">
            Grocery Lists
          </h1>
          <p className="text-sm text-stone-600 mt-1">
            Organize manual shopping lists and meal plan ingredients by category.
          </p>
        </div>

        {/* Create Manual List */}
        <form onSubmit={handleCreateList} className="flex items-center gap-2">
          <input
            type="text"
            value={newListName}
            onChange={(e) => setNewListName(e.target.value)}
            placeholder="New grocery list name..."
            className="px-3.5 py-2 rounded-xl border border-stone-200 bg-white text-xs text-stone-800 focus:outline-none focus:border-[#9A3412]"
          />
          <button
            type="submit"
            disabled={creating || !newListName.trim()}
            className="px-4 py-2 rounded-xl bg-[#9A3412] text-white text-xs font-bold hover:bg-[#802B0F] disabled:opacity-50 flex items-center gap-1.5"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>{creating ? "Creating..." : "New List"}</span>
          </button>
        </form>
      </div>

      {error && (
        <div className="p-3.5 rounded-2xl bg-red-50 border border-red-200 text-xs font-medium text-red-700">
          {error}
        </div>
      )}

      {/* List Switcher */}
      {lists.length > 1 && (
        <div className="flex flex-wrap items-center gap-2">
          {lists.map((list) => (
            <button
              key={list.id}
              onClick={() => setSelectedListId(list.id)}
              className={`px-3.5 py-1.5 rounded-xl text-xs font-bold border transition-colors flex items-center gap-1.5 ${
                activeList?.id === list.id
                  ? "bg-[#9A3412] text-white border-[#9A3412]"
                  : "bg-white text-stone-700 border-stone-200 hover:bg-stone-50"
              }`}
            >
              <ListChecks className="w-3.5 h-3.5" />
              <span>{list.name}</span>
              <span className="opacity-75">({list.items?.length ?? 0})</span>
            </button>
          ))}
        </div>
      )}

      {loading ? (
        <div className="text-center py-20 text-stone-400 font-medium">
          Loading grocery lists...
        </div>
      ) : !activeList || activeList.items?.length === 0 ? (
        <div className="text-center py-20 bg-white rounded-3xl border border-[#F2E6E2] space-y-4">
          <ShoppingCart className="w-12 h-12 text-stone-300 mx-auto" />
          <div className="space-y-1">
            <h3 className="font-bold text-stone-800 text-lg">
              {activeList ? `${activeList.name} is Empty` : "No Grocery Lists Yet"}
            </h3>
            <p className="text-xs text-stone-500 max-w-sm mx-auto">
              Plan meals in your meal planner or create a manual grocery list above to track items by category.
            </p>
          </div>
          <a
            href="/meal-planner"
            className="inline-block px-5 py-2.5 rounded-xl bg-[#9A3412] text-white font-bold text-xs hover:bg-[#802B0F]"
          >
            Go to Meal Planner
          </a>
        </div>
      ) : (
        <div className="space-y-8">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {Object.entries(categories).map(([catName, items]) => (
              <div
                key={catName}
                className="bg-white rounded-3xl p-6 border border-[#F2E6E2] shadow-sm space-y-4"
              >
                <div className="flex items-center justify-between border-b border-stone-100 pb-2">
                  <h3 className="font-black text-sm uppercase tracking-wider text-[#0F172A]">
                    {catName}
                  </h3>
                  <span className="text-xs font-semibold text-stone-400">
                    {items.length} items
                  </span>
                </div>

                <ul className="space-y-2 text-xs">
                  {items.map((it) => (
                    <li
                      key={it.id}
                      onClick={() => handleToggleItem(it.id)}
                      className={`flex items-center justify-between p-2.5 rounded-xl border cursor-pointer transition-all ${
                        it.is_purchased
                          ? "bg-stone-50 border-stone-200 text-stone-400 line-through"
                          : "bg-white border-stone-200/80 hover:border-[#9A3412]"
                      }`}
                    >
                      <div className="flex items-center gap-2.5">
                        <div
                          className={`w-4 h-4 rounded-md border flex items-center justify-center transition-colors ${
                            it.is_purchased
                              ? "bg-[#059669] border-[#059669] text-white"
                              : "border-stone-300"
                          }`}
                        >
                          {it.is_purchased && <Check className="w-3 h-3 stroke-[3]" />}
                        </div>
                        <span className="font-semibold">{it.item_name}</span>
                      </div>

                      {(it.quantity !== null && it.quantity !== undefined) && (
                        <span className="font-bold text-stone-600">
                          {it.quantity} {it.unit || ""}
                        </span>
                      )}
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
