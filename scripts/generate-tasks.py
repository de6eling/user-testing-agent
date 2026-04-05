#!/usr/bin/env python3
"""
POC: Auto-generate usability task YAML files from the Redo codebase.

Explores the merchant app's route definitions, identifies product/feature gating,
and uses an LLM to generate natural-language task descriptions.

Usage:
    python3 scripts/generate-tasks.py [--output-dir tasks/generated] [--dry-run] [--products returns,warranties]
"""

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
import yaml

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# Path to the Redo repo -- read from ux-agent.config.yaml or fall back to ~/redo
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
CONFIG_PATH = PROJECT_ROOT / "ux-agent.config.yaml"

def _load_config() -> dict:
    if CONFIG_PATH.exists():
        with open(CONFIG_PATH) as f:
            return yaml.safe_load(f) or {}
    return {}

_config = _load_config()
REDO_REPO = Path(os.path.expanduser(_config.get("target_repo", "~/redo")))
MERCHANT_APP_SRC = REDO_REPO / "redo" / "merchant" / "app" / "src"
ROUTING_DIR = MERCHANT_APP_SRC / "app" / "navigation" / "routing"
SIDE_NAV_DIR = MERCHANT_APP_SRC / "app" / "navigation" / "side-navigation"
SUITE_DIR = MERCHANT_APP_SRC / "redo-suite"

# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass
class RouteInfo:
    """A discovered route in the merchant app."""
    section: str              # Top-level section (e.g. "marketing", "order-management")
    path: str                 # URL path fragment (e.g. "email-sms/campaigns")
    full_path: str            # Full path pattern (e.g. "/stores/:storeId/marketing/email-sms/campaigns")
    breadcrumb: str           # Human-readable name from the breadcrumb handle
    component_import: str     # Lazy import path for the page component
    route_file: str           # Source file where this route is defined
    requires_products: list[str] = field(default_factory=list)
    requires_settings: list[str] = field(default_factory=list)
    difficulty: str = "moderate"
    children: list[str] = field(default_factory=list)  # child route paths

# ---------------------------------------------------------------------------
# Product / settings discovery
#
# This maps team.settings flags to the RedoInternalProduct enum values.
# The mapping is hand-maintained because the relationship between settings
# keys and product enum values is not 1:1 in the codebase -- it's spread
# across the *-cloud.tsx context providers.
#
# TODO: Parse the *-cloud.tsx files automatically to extract these mappings.
# ---------------------------------------------------------------------------

# Maps a settings path (e.g. "returns.enabled") to the RedoInternalProduct
# enum value(s) that must be active.
SETTINGS_TO_PRODUCT: dict[str, list[str]] = {
    "returns.enabled": ["RETURNS"],
    "warranties.enabled": ["WARRANTY"],
    "packageProtection.enabled": ["PACKAGE_PROTECTION"],
    "outboundLabels.newOmsEnabled": ["OMS"],
    "marketing.enabled": ["EMAIL_SMS"],
    "orderTracking.enabled": ["ORDER_TRACKING"],
    "reviews.enabled": ["REVIEW"],
    "tnpl.enabled": [],  # Try Now Pay Later -- not a separate product flag
    "support.enabled": ["SUPPORT_AI"],
    "checkoutOptimization.enabled": ["CHECKOUT_OPTIMIZATION"],
    "ims.enabled": ["IMS"],
    "aeo.enabled": ["AEO"],
    "loyalty.enabled": ["LOYALTY"],
}

# Maps top-level navigation sections to the settings / products that gate them.
# This is the primary mapping used during route discovery.
#
# Each entry is:
#   section_name -> {
#       "settings_check": the settings path that enables the section,
#       "products": list of RedoInternalProduct values required
#   }
#
# TODO: Some sections have more nuanced gating (e.g. conversion requires
# both checkoutOptimization AND shopify platform). Capture platform
# requirements separately.
SECTION_PRODUCT_GATES: dict[str, dict] = {
    "home": {
        "settings_check": None,
        "products": [],
        "notes": "Always available",
    },
    "marketing": {
        "settings_check": "marketing.enabled OR orderTracking.enabled OR reviews.enabled",
        "products": ["EMAIL_SMS"],  # At minimum; sub-routes may need ORDER_TRACKING, REVIEW, etc.
        "notes": "Marketing cloud is enabled if any of: emailSms, orderTracking, returnTracking, tnpl, or reviews are enabled",
    },
    "order-management": {
        "settings_check": "returns.enabled (and others)",
        "products": ["RETURNS"],  # Base product; sub-routes need WARRANTY, OMS, etc.
        "notes": "Operations section; sub-items gated individually",
    },
    "support": {
        "settings_check": "support.enabled",
        "products": ["SUPPORT_AI"],
        "notes": "Support / helpdesk section",
    },
    "conversion": {
        "settings_check": "checkoutOptimization.enabled",
        "products": ["CHECKOUT_OPTIMIZATION"],
        "notes": "Also requires Shopify platform",
    },
    "inventory": {
        "settings_check": "ims.enabled",
        "products": ["IMS"],
        "notes": "Inventory management system",
    },
    "customer": {
        "settings_check": None,
        "products": [],
        "notes": "Always available (customer records)",
    },
    "finance": {
        "settings_check": None,  # TODO: disputes has its own gate
        "products": [],
        "notes": "Finance/disputes section; may have internal gates",
    },
    "aeo": {
        "settings_check": "aeo.enabled",
        "products": ["AEO"],
        "notes": "AI Engine Optimization",
    },
    "messaging": {
        "settings_check": None,
        "products": [],
        "notes": "Messaging configuration; gating unclear",
    },
    "settings": {
        "settings_check": None,
        "products": [],
        "notes": "Settings always available",
    },
    "redo-supplies": {
        "settings_check": None,
        "products": [],
        "notes": "Redo Supplies shop; available to all teams",
    },
}

# Sub-section product requirements within marketing
MARKETING_SUB_PRODUCTS: dict[str, list[str]] = {
    "email-sms": ["EMAIL_SMS"],
    "automations": ["EMAIL_SMS"],
    "reviews": ["REVIEW"],
    "loyalty": ["LOYALTY"],
    "tracking": ["ORDER_TRACKING"],
    "recover": ["EMAIL_SMS"],
    "marketing-agent": ["EMAIL_SMS"],
    "text-concierge": ["EMAIL_SMS"],
    "contextual": ["EMAIL_SMS"],  # Also needs feature flag
    "analytics": [],  # Available if any marketing product is on
}

# Sub-section product requirements within order-management
ORDER_MGMT_SUB_PRODUCTS: dict[str, list[str]] = {
    "returns": ["RETURNS"],
    "warranties": ["WARRANTY"],
    "claims": ["PACKAGE_PROTECTION"],
    "outbound-labels": ["OMS"],
    "wms": ["WMS"],
    "recycle": ["RETURNS"],  # Also needs recycling settings
    "order-edits": [],
    "registrations": ["WARRANTY"],
    "analytics": [],
    "warehouse": ["OMS"],
}

# ---------------------------------------------------------------------------
# Route parsing
#
# We parse the TypeScript route files with regex. This is intentionally rough --
# a proper AST parser (e.g. ts-morph) would be more reliable but adds a heavy
# dependency for a POC.
#
# TODO: Consider using tree-sitter-typescript for more robust parsing.
# ---------------------------------------------------------------------------

def parse_route_file(filepath: Path, section: str) -> list[RouteInfo]:
    """
    Parse a *-routes.tsx file to extract route definitions.

    Uses regex to find path strings and lazy() import paths.
    This is a heuristic approach -- it won't catch every route pattern
    but covers the common cases in the Redo codebase.
    """
    if not filepath.exists():
        return []

    content = filepath.read_text()
    routes: list[RouteInfo] = []

    # Build a tree of routes by tracking nesting via brace depth
    parsed_routes = _parse_routes_recursive(content, section)

    for path, breadcrumb, component_import in parsed_routes:
        # Skip parameter-only paths, wildcards, and index redirects
        if path == "*" or (path.startswith(":") and "/" not in path):
            continue

        # Determine full path
        full_path = f"/stores/:storeId/{section}/{path}"

        # Determine product requirements
        requires_products = _get_products_for_route(section, path)

        route = RouteInfo(
            section=section,
            path=path,
            full_path=full_path,
            breadcrumb=breadcrumb or _path_to_name(path),
            component_import=component_import,
            route_file=str(filepath.relative_to(REDO_REPO)),
            requires_products=requires_products,
        )
        routes.append(route)

    return routes


def _parse_routes_recursive(content: str, section: str) -> list[tuple[str, str, str]]:
    """
    Extract routes as (path, breadcrumb, component_import) tuples.

    Uses a simpler line-based approach: scan for path: "..." lines,
    then look nearby for breadcrumb and import statements.

    We track parent paths to build compound paths for nested routes.

    TODO: This is still heuristic. A proper AST parser would be better.
    """
    results = []

    # Strategy: find all { path: "...", ... } objects and their imports.
    # We use a state machine tracking brace depth to understand parent-child nesting.

    # First, find the main routes array (the exported const)
    # Then parse each route entry

    lines = content.split('\n')
    path_stack: list[str] = []  # Track parent paths for nesting
    brace_depth = 0
    depth_at_path: list[int] = []  # Brace depth when each path was pushed

    current_path = ""
    current_breadcrumb = ""
    current_import = ""
    in_route_object = False
    route_object_depth = 0

    for i, line in enumerate(lines):
        stripped = line.strip()

        # Track brace depth
        opens = line.count('{') + line.count('[')
        closes = line.count('}') + line.count(']')
        # Subtract braces inside strings (rough heuristic)
        brace_depth += opens - closes

        # Pop parent paths when we exit their scope
        while depth_at_path and brace_depth <= depth_at_path[-1]:
            depth_at_path.pop()
            if path_stack:
                path_stack.pop()

        # Detect path: "..."
        path_match = re.search(r'path:\s*["\']([^"\']+)["\']', stripped)
        if path_match:
            segment = path_match.group(1)
            current_path = segment
            route_object_depth = brace_depth

            # Look ahead for breadcrumb and import -- but only within the same
            # route object. We limit to ~15 lines and stop at the next 'path:' key
            # to avoid bleeding into sibling route definitions.
            current_breadcrumb = ""
            current_import = ""
            lookahead_lines = []
            for la_line in lines[i:i+20]:
                # Stop if we hit another path: definition (sibling route)
                if la_line != lines[i] and re.search(r'path:\s*["\']', la_line.strip()):
                    break
                lookahead_lines.append(la_line)
            lookahead = '\n'.join(lookahead_lines)

            # Look for breadcrumb on the same line or the handle object
            bc_match = re.search(r'breadcrumb:\s*["\']([^"\']+)["\']', lookahead)
            if bc_match:
                current_breadcrumb = bc_match.group(1)

            # Look for the actual page component import (not Page wrapper)
            for imp_match in re.finditer(r'import\(\s*["\']([^"\']+)["\']', lookahead):
                imp_path = imp_match.group(1)
                # Skip the Page wrapper
                if imp_path in ('../../page', '../../../page', '../../page.tsx'):
                    continue
                current_import = imp_path
                break

            # Build the full compound path from parent paths
            parent_path = "/".join(path_stack) if path_stack else ""
            full_segment = f"{parent_path}/{current_path}" if parent_path else current_path

            # Record this route
            results.append((full_segment, current_breadcrumb, current_import))

            # Check if this route has children (look for 'children:' or 'children =' nearby)
            has_children = 'children' in lookahead[:200]
            if has_children:
                path_stack.append(current_path)
                depth_at_path.append(brace_depth)

    return results


def _path_to_name(path: str) -> str:
    """Convert a URL path fragment to a human-readable name."""
    # Take the last segment, replace hyphens with spaces, title case
    last = path.rstrip("/").split("/")[-1]
    return last.replace("-", " ").title()


def _get_products_for_route(section: str, path: str) -> list[str]:
    """
    Determine which products are required for a given route.

    Uses the section-level gates plus sub-section mappings.

    TODO: This is a rough heuristic. Some routes have additional
    runtime gating (feature flags, team-specific checks) that we
    don't capture here.
    """
    products = []

    # Add section-level products
    gate = SECTION_PRODUCT_GATES.get(section, {})
    products.extend(gate.get("products", []))

    # Add sub-section products for marketing and order-management
    if section == "marketing":
        first_segment = path.split("/")[0]
        sub_products = MARKETING_SUB_PRODUCTS.get(first_segment, [])
        products.extend(sub_products)
    elif section == "order-management":
        first_segment = path.split("/")[0]
        sub_products = ORDER_MGMT_SUB_PRODUCTS.get(first_segment, [])
        products.extend(sub_products)

    # Deduplicate
    return list(dict.fromkeys(products))

# ---------------------------------------------------------------------------
# Route discovery
# ---------------------------------------------------------------------------

# Maps route file basenames to section names
ROUTE_FILE_SECTIONS: dict[str, str] = {
    "home-routes.tsx": "home",
    "marketing-routes.tsx": "marketing",
    "order-management-routes.tsx": "order-management",
    "support-routes.tsx": "support",
    "support-v2-routes.tsx": "support",  # V2 support routes share the same section
    "conversion-routes.tsx": "conversion",
    "inventory-routes.tsx": "inventory",
    "customers-routes.tsx": "customer",
    "customer-portal-builder-routes.tsx": "customer",  # Customer portal builder
    "finance-routes.tsx": "finance",
    "aeo-routes.tsx": "aeo",
    "messaging-routes.tsx": "messaging",
    "settings-routes.tsx": "settings",
    "redo-supplies-routes.tsx": "redo-supplies",
    "warehouse-routes.tsx": "order-management",  # Warehouse is under operations
}


def discover_routes() -> list[RouteInfo]:
    """
    Walk the routing directory and parse each route file.
    Returns a flat list of all discovered routes.
    """
    all_routes = []

    if not ROUTING_DIR.exists():
        print(f"ERROR: Routing directory not found at {ROUTING_DIR}", file=sys.stderr)
        print("Is the Redo repo path correct in ux-agent.config.yaml?", file=sys.stderr)
        sys.exit(1)

    for route_file in sorted(ROUTING_DIR.glob("*-routes.tsx")):
        section = ROUTE_FILE_SECTIONS.get(route_file.name)
        if not section:
            print(f"  [SKIP] Unknown route file: {route_file.name}", file=sys.stderr)
            continue

        routes = parse_route_file(route_file, section)
        all_routes.extend(routes)
        print(f"  [{section}] Found {len(routes)} routes in {route_file.name}", file=sys.stderr)

    return all_routes


def filter_taskable_routes(routes: list[RouteInfo]) -> list[RouteInfo]:
    """
    Filter routes down to those that make good usability tasks.

    We want leaf routes that represent actual pages a user would visit,
    not redirects, wrappers, or parameter-only routes.
    """
    taskable = []

    for route in routes:
        path = route.path

        # Skip pure parameter routes (e.g., ":id")
        if path.startswith(":"):
            continue

        # Skip wildcard catch-alls
        if path == "*":
            continue

        # Skip routes that contain parameter segments (detail views needing context)
        # e.g., "suppliers/:supplierId", "assistant/:threadId?"
        if ":" in path:
            continue

        # Skip routes containing wildcards
        if "*" in path:
            continue

        # Skip setup/onboarding/welcome/about pages (not normal user tasks)
        skip_patterns = ["welcome", "onboard", "setup", "about", "dev"]
        if any(pat in path.lower() for pat in skip_patterns):
            continue

        # Skip very deeply nested routes (likely sub-detail views)
        if path.count("/") > 2:
            continue

        # Skip the settings section entirely -- it produces too many routes
        # and settings pages don't make great usability tasks (they're mostly forms)
        # TODO: Selectively include key settings pages
        if route.section == "settings":
            continue

        # Skip routes whose component is just the Page wrapper
        if route.component_import in ("../../page", "../../../page", "../../page.tsx"):
            continue

        # Must have a component (i.e., renders something) or at least a breadcrumb
        if not route.component_import and not route.breadcrumb:
            continue

        taskable.append(route)

    return taskable


def deduplicate_routes(routes: list[RouteInfo]) -> list[RouteInfo]:
    """Remove duplicate routes based on full_path."""
    seen = set()
    deduped = []
    for route in routes:
        if route.full_path not in seen:
            seen.add(route.full_path)
            deduped.append(route)
    return deduped

# ---------------------------------------------------------------------------
# LLM task generation
# ---------------------------------------------------------------------------

def generate_task_description(route: RouteInfo) -> dict:
    """
    Use Claude to generate a natural-language task description from a route.

    Falls back to a template-based description if the API call fails.
    """
    try:
        from anthropic import Anthropic
        client = Anthropic()

        prompt = f"""You are helping create usability test tasks for a merchant dashboard web application called Redo.

Given the following route information, generate a realistic task that a merchant user might want to accomplish on this page. Write from the perspective of a store owner/manager who wants to get something done -- NOT a tester.

Route information:
- Section: {route.section}
- Page path: {route.full_path}
- Page name: {route.breadcrumb}
- Component: {route.component_import}
- Required products: {', '.join(route.requires_products) if route.requires_products else 'None (always available)'}

Return a JSON object with these fields:
- "name": a short kebab-case slug for the task prefixed with the section (e.g., "operations-check-return-analytics", "marketing-create-email-campaign")
- "description": 1-2 sentences describing the task from the user's perspective. Be specific and action-oriented. Don't mention technical details like routes or components.
- "difficulty": one of "easy", "moderate", or "hard" based on how many steps/decisions are involved
- "interaction_targets": a list of 2-4 things the user needs to interact with on the page (buttons, forms, tables, etc.)
- "completion_signal": a brief description of what indicates the task is done

Return ONLY valid JSON, no markdown fencing."""

        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=500,
            messages=[{"role": "user", "content": prompt}],
        )

        text = response.content[0].text.strip()
        # Strip any accidental markdown fencing
        if text.startswith("```"):
            text = re.sub(r'^```\w*\n?', '', text)
            text = re.sub(r'\n?```$', '', text)

        return json.loads(text)

    except ImportError:
        print("  [WARN] anthropic package not installed, using template description", file=sys.stderr)
        return _template_description(route)
    except Exception as e:
        print(f"  [WARN] LLM call failed ({e}), using template description", file=sys.stderr)
        return _template_description(route)


def _template_description(route: RouteInfo) -> dict:
    """Fallback template-based task description when LLM is unavailable."""
    path_slug = route.path.replace("/", "-").strip("-").lower()
    if not path_slug:
        path_slug = route.section
    path_slug = re.sub(r'[^a-z0-9-]', '', path_slug)

    # Include section prefix to avoid name collisions (e.g., multiple "analytics" pages)
    section_slug = route.section.lower().replace(" ", "-")
    name = f"{section_slug}-{path_slug}"
    # Collapse double hyphens
    name = re.sub(r'-+', '-', name)

    section_display = route.section.replace('-', ' ').title()

    return {
        "name": name,
        "description": f"Navigate to the {route.breadcrumb} page in the {section_display} section and explore the available options.",
        "difficulty": "moderate",
        "interaction_targets": [f"{route.breadcrumb} page content"],
        "completion_signal": f"The user can see the {route.breadcrumb} page loaded with data.",
    }

# ---------------------------------------------------------------------------
# YAML output
# ---------------------------------------------------------------------------

def route_to_task_yaml(route: RouteInfo, llm_desc: dict) -> str:
    """Convert a route + LLM description into a task YAML string."""

    task = {
        "name": llm_desc.get("name", route.path.replace("/", "-")),
        "description": llm_desc.get("description", f"Explore the {route.breadcrumb} page."),
        "start_url": "/home",
        "requires_products": route.requires_products if route.requires_products else None,
        "success_criteria": {
            "navigation_target": route.full_path,
            "interaction_targets": llm_desc.get("interaction_targets", []),
            "completion_signal": llm_desc.get("completion_signal", ""),
        },
        "difficulty": llm_desc.get("difficulty", "moderate"),
        "codebase_references": {
            "route_file": route.route_file,
            "components": [route.component_import] if route.component_import else ["TBD"],
            "api_endpoint": "TBD",
        },
    }

    # Remove None values
    task = {k: v for k, v in task.items() if v is not None}

    return yaml.dump(task, default_flow_style=False, sort_keys=False, allow_unicode=True)

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Generate usability task YAML files from the Redo codebase."
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Directory to write generated task files. If not set, prints to stdout.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print tasks to stdout without writing files.",
    )
    parser.add_argument(
        "--products",
        type=str,
        default=None,
        help="Comma-separated list of product flags to filter by (e.g., 'RETURNS,WARRANTY,EMAIL_SMS'). Only generates tasks for routes available with these products.",
    )
    parser.add_argument(
        "--sections",
        type=str,
        default=None,
        help="Comma-separated list of sections to include (e.g., 'marketing,support'). Default: all.",
    )
    parser.add_argument(
        "--no-llm",
        action="store_true",
        help="Skip LLM calls and use template descriptions instead.",
    )
    parser.add_argument(
        "--max-tasks",
        type=int,
        default=None,
        help="Maximum number of tasks to generate (useful for testing).",
    )
    args = parser.parse_args()

    print("=== Redo Task Generator (POC) ===\n", file=sys.stderr)

    # Step 1: Discover routes
    print("Discovering routes...", file=sys.stderr)
    all_routes = discover_routes()
    print(f"\nFound {len(all_routes)} total routes.\n", file=sys.stderr)

    # Step 2: Filter to taskable routes
    taskable = filter_taskable_routes(all_routes)
    taskable = deduplicate_routes(taskable)
    print(f"Filtered to {len(taskable)} taskable routes.\n", file=sys.stderr)

    # Step 3: Filter by products if specified
    if args.products:
        allowed_products = set(p.strip().upper() for p in args.products.split(","))
        original_count = len(taskable)
        taskable = [
            r for r in taskable
            if not r.requires_products  # Routes with no product requirement are always included
            or all(p in allowed_products for p in r.requires_products)
        ]
        print(f"Product filter ({args.products}): {original_count} -> {len(taskable)} routes.\n", file=sys.stderr)

    # Step 4: Filter by sections if specified
    if args.sections:
        allowed_sections = set(s.strip().lower() for s in args.sections.split(","))
        taskable = [r for r in taskable if r.section in allowed_sections]
        print(f"Section filter: {len(taskable)} routes remaining.\n", file=sys.stderr)

    # Step 5: Limit if requested
    if args.max_tasks and len(taskable) > args.max_tasks:
        taskable = taskable[:args.max_tasks]
        print(f"Limited to {args.max_tasks} tasks.\n", file=sys.stderr)

    # Step 6: Generate descriptions and output
    output_dir = args.output_dir
    if output_dir and not args.dry_run:
        output_dir.mkdir(parents=True, exist_ok=True)

    print(f"Generating {len(taskable)} task descriptions...\n", file=sys.stderr)

    generated_count = 0
    for i, route in enumerate(taskable):
        print(f"  [{i+1}/{len(taskable)}] {route.section}/{route.path} ...", file=sys.stderr)

        if args.no_llm:
            desc = _template_description(route)
        else:
            desc = generate_task_description(route)

        task_yaml = route_to_task_yaml(route, desc)
        task_name = desc.get("name", f"task-{i}")

        if args.dry_run or not output_dir:
            print(f"--- {task_name}.yaml ---")
            print(task_yaml)
        else:
            filename = f"{task_name}.yaml"
            filepath = output_dir / filename
            filepath.write_text(task_yaml)
            print(f"    -> wrote {filepath}", file=sys.stderr)

        generated_count += 1

    print(f"\nDone! Generated {generated_count} tasks.", file=sys.stderr)

    # Print summary of product requirements
    if generated_count > 0:
        print("\n=== Product Requirements Summary ===", file=sys.stderr)
        product_counts: dict[str, int] = {}
        for route in taskable:
            for p in route.requires_products:
                product_counts[p] = product_counts.get(p, 0) + 1
        if product_counts:
            for product, count in sorted(product_counts.items(), key=lambda x: -x[1]):
                print(f"  {product}: {count} tasks", file=sys.stderr)
        else:
            print("  (no product requirements for generated tasks)", file=sys.stderr)
        no_gate = sum(1 for r in taskable if not r.requires_products)
        if no_gate:
            print(f"  (no gate): {no_gate} tasks", file=sys.stderr)


if __name__ == "__main__":
    main()
