#!/usr/bin/env python3
"""
Generate a markdown report of Cursor usage costs and metrics.
Analyzes usage data from CSV file.
"""

import csv
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

CSV_FILE = "usage-events-2025.csv"
REPORT_FILE = "usage_report_2025.md"


def parse_int(value: str) -> int:
    """Safely parse integer from CSV value."""
    if not value or value == '' or value == 'NaN':
        return 0
    try:
        return int(float(value))
    except (ValueError, TypeError):
        return 0


def parse_float(value: str) -> float:
    """Safely parse float from CSV value."""
    if not value or value == '' or value == 'NaN':
        return 0.0
    try:
        return float(value)
    except (ValueError, TypeError):
        return 0.0


def analyze_usage_data(csv_file: str) -> dict:
    """Analyze usage data from CSV file."""
    stats = {
        'total_requests': 0,
        'total_cost': 0.0,
        'total_input_tokens': 0,
        'total_output_tokens': 0,
        'total_cache_read_tokens': 0,
        'total_tokens': 0,
        'by_model': defaultdict(lambda: {
            'requests': 0,
            'cost': 0.0,
            'input_tokens': 0,
            'output_tokens': 0,
            'cache_read_tokens': 0,
            'total_tokens': 0,
        }),
        'by_kind': defaultdict(lambda: {
            'requests': 0,
            'cost': 0.0
        }),
        'date_range': {'start': None, 'end': None}
    }
    
    filtered_count = 0
    
    with open(csv_file, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        
        for row in reader:
            kind = row.get('Kind', '').strip()
            
            # Filter out "Errored, No Charge" rows
            if 'Errored, No Charge' in kind:
                filtered_count += 1
                continue
            
            model = row.get('Model', '').strip()
            date_str = row.get('Date', '').strip()
            
            # Parse tokens
            input_with_cache = parse_int(row.get('Input (w/ Cache Write)', ''))
            input_without_cache = parse_int(row.get('Input (w/o Cache Write)', ''))
            cache_read = parse_int(row.get('Cache Read', ''))
            output_tokens = parse_int(row.get('Output Tokens', ''))
            total_tokens = parse_int(row.get('Total Tokens', ''))
            cost = parse_float(row.get('Cost', ''))
            
            # Calculate actual input tokens (excluding cache reads)
            actual_input_tokens = input_with_cache + input_without_cache
            
            # Update totals
            stats['total_requests'] += 1
            stats['total_cost'] += cost
            stats['total_input_tokens'] += actual_input_tokens
            stats['total_output_tokens'] += output_tokens
            stats['total_cache_read_tokens'] += cache_read
            stats['total_tokens'] += total_tokens
            
            # Update by model
            model_stats = stats['by_model'][model]
            model_stats['requests'] += 1
            model_stats['cost'] += cost
            model_stats['input_tokens'] += actual_input_tokens
            model_stats['output_tokens'] += output_tokens
            model_stats['cache_read_tokens'] += cache_read
            model_stats['total_tokens'] += total_tokens
            
            # Update by kind
            kind_stats = stats['by_kind'][kind]
            kind_stats['requests'] += 1
            kind_stats['cost'] += cost
            
            # Update date range
            if date_str:
                try:
                    date_obj = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
                    if stats['date_range']['start'] is None or date_obj < stats['date_range']['start']:
                        stats['date_range']['start'] = date_obj
                    if stats['date_range']['end'] is None or date_obj > stats['date_range']['end']:
                        stats['date_range']['end'] = date_obj
                except:
                    pass
    
    print(f"Filtered out {filtered_count} rows with 'Errored, No Charge' status")
    return stats


def format_number(num: float, decimals: int = 2) -> str:
    """Format number with commas and decimals."""
    return f"{num:,.{decimals}f}"


def generate_markdown_report(stats: dict) -> str:
    """Generate markdown report from statistics."""
    report = []
    
    # Header
    report.append("# Cursor Usage Report 2025\n")
    report.append(f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    
    # Date range
    if stats['date_range']['start'] and stats['date_range']['end']:
        start_str = stats['date_range']['start'].strftime('%Y-%m-%d')
        end_str = stats['date_range']['end'].strftime('%Y-%m-%d')
        report.append(f"**Date Range:** {start_str} to {end_str}\n")
    
    # Summary
    report.append("## Summary\n")
    report.append(f"- **Total Requests:** {stats['total_requests']:,}")
    report.append(f"- **Total Cost:** ${format_number(stats['total_cost'])}")
    report.append(f"- **Total Input Tokens:** {stats['total_input_tokens']:,}")
    report.append(f"- **Total Output Tokens:** {stats['total_output_tokens']:,}")
    report.append(f"- **Total Cache Read Tokens:** {stats['total_cache_read_tokens']:,}")
    report.append(f"- **Total Tokens:** {stats['total_tokens']:,}")
    report.append("")
    
    # By Model
    report.append("## Usage by Model\n")
    report.append("| Model | Requests | Cost | Input Tokens | Output Tokens | Cache Read | Total Tokens |")
    report.append("|-------|----------|------|--------------|---------------|------------|--------------|")
    
    # Sort by cost descending
    sorted_models = sorted(
        stats['by_model'].items(),
        key=lambda x: x[1]['cost'],
        reverse=True
    )
    
    for model, model_stats in sorted_models:
        report.append(
            f"| {model} | "
            f"{model_stats['requests']:,} | "
            f"${format_number(model_stats['cost'])} | "
            f"{model_stats['input_tokens']:,} | "
            f"{model_stats['output_tokens']:,} | "
            f"{model_stats['cache_read_tokens']:,} | "
            f"{model_stats['total_tokens']:,} |"
        )
    
    report.append("")
    
    # By Kind
    report.append("## Usage by Kind\n")
    report.append("| Kind | Requests | Cost |")
    report.append("|------|----------|------|")
    
    sorted_kinds = sorted(
        stats['by_kind'].items(),
        key=lambda x: x[1]['cost'],
        reverse=True
    )
    
    for kind, kind_stats in sorted_kinds:
        report.append(
            f"| {kind} | "
            f"{kind_stats['requests']:,} | "
            f"${format_number(kind_stats['cost'])} |"
        )
    
    report.append("")
    
    # Token Efficiency
    report.append("## Token Efficiency\n")
    if stats['total_tokens'] > 0:
        cache_hit_rate = (stats['total_cache_read_tokens'] / stats['total_tokens']) * 100
        report.append(f"- **Cache Hit Rate:** {format_number(cache_hit_rate, 2)}%")
        report.append(f"- **Average Tokens per Request:** {format_number(stats['total_tokens'] / stats['total_requests'], 0)}")
        report.append(f"- **Average Cost per Request:** ${format_number(stats['total_cost'] / stats['total_requests'], 4)}")
        report.append(f"- **Cost per 1M Tokens:** ${format_number((stats['total_cost'] / stats['total_tokens']) * 1_000_000, 2)}")
        report.append("")
    
    return "\n".join(report)


def main():
    """Main function."""
    csv_path = Path(CSV_FILE)
    if not csv_path.exists():
        print(f"Error: CSV file '{CSV_FILE}' not found", file=sys.stderr)
        sys.exit(1)
    
    # Analyze usage data
    print(f"Analyzing usage data from {CSV_FILE}...")
    stats = analyze_usage_data(CSV_FILE)
    
    # Generate report
    print("Generating markdown report...")
    report = generate_markdown_report(stats)
    
    # Write report
    report_path = Path(REPORT_FILE)
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write(report)
    
    print(f"\nReport generated: {REPORT_FILE}")
    print(f"\nSummary:")
    print(f"  Total Requests: {stats['total_requests']:,}")
    print(f"  Total Cost: ${format_number(stats['total_cost'])}")
    print(f"  Total Tokens: {stats['total_tokens']:,}")


if __name__ == "__main__":
    main()
