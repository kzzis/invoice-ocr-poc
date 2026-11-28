// Shape of the JSON returned by POST /api/analyze.

export interface Region {
  page: number;
  /** x1,y1,x2,y2,... in the page's own unit (inch for PDF, pixel for images). */
  polygon: number[];
}

export interface Cell {
  value: string;
  confidence: number | null;
  regions: Region[];
}

export type Row = Record<string, Cell | undefined>;

export interface Invoice {
  doc_confidence: number | null;
  header: Record<string, Cell | undefined>;
  items: Row[];
  tax_details: Row[];
  payment_details: Row[];
  all_field_names: string[];
}

export interface PageInfo {
  page: number;
  width: number;
  height: number;
}

export interface Summary {
  file: string;
  pages: number;
  invoices: Invoice[];
  page_info: PageInfo[];
}
