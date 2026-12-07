# -*- coding: utf-8 -*-
# Copyright (c) 2017-2026, libracore and contributors
# For license information, please see license.txt

from __future__ import unicode_literals
import frappe
from datetime import datetime

def execute(filters=None):
    columns, data = [], []

    # prepare columns
    columns = [
        "Country::100", 
        "Tax ID::150", 
        "Revenue::150", 
        "Code::100"
    ]
    
    # prepare filters
    today = datetime.today()
    if filters.month:
        month = filters.month
    else:
        month = today.month;
    if filters.year:
        year = filters.year
    else:
        year = today.year;    
        
    data = get_data(month, year, zm_class=filters.get("class"))

    return columns, data

def get_data(month, year, zm_class):
    # prepare timeframe
    month2 = month + 1
    if month2 > 12:
        month2 = month2 - 12
        year2 = year + 1
    else:
        year2 = year
    
    # prepare query
    sql_query = """SELECT 
          SUBSTRING(`tabCustomer`.`tax_id`, 1, 2) AS `country`,
          `tabCustomer`.`tax_id` AS `tax_id`, 
          FLOOR(SUM(`tabSales Invoice`.`base_net_total`)) AS `amount`,
          IF(`tabSales Invoice`.`taxes_and_charges` LIKE "%%017%%", "", "J") AS `code`
        FROM `tabSales Invoice`
        LEFT JOIN `tabCustomer` ON `tabSales Invoice`.`customer` = `tabCustomer`.`name`
        WHERE 
          `tabSales Invoice`.`docstatus` = 1
          AND `tabSales Invoice`.`posting_date` >= %(from_date)s
          AND `tabSales Invoice`.`posting_date` < %(to_date)s
          AND `tabCustomer`.`steuerregion` = "EU"
        """
    
    if zm_class == "-":
        sql_query += """ AND `tabSales Invoice`.`taxes_and_charges` LIKE "%%017%%" """
    elif zm_class == "J":
        sql_query += """ AND `tabSales Invoice`.`taxes_and_charges` LIKE "%%021%%" """
    
    sql_query += """GROUP BY (CONCAT(`tabCustomer`.`tax_id`, ":", `tabSales Invoice`.`taxes_and_charges`));"""
    
    # run query, as list, otherwise export to Excel fails 
    data = frappe.db.sql(
        sql_query, 
        {
            "from_date": "{year}-{month}-01".format(year=year, month=month),
            "to_date": "{year2}-{month2}-01".format(year2=year2, month2=month2)
        },
        as_list = True
    )
    return data
    
@frappe.whitelist()
def generate_transfer_file(month, year, zm_class):
    #try:        
    # fetch data
    data = get_data(int(month), int(year), zm_class)
    # create xml header
    content = make_line("<?xml version=\"1.0\" encoding=\"UTF-8\"?>")
    # define xml root node
    content += make_line("<ERKLAERUNGS_UEBERMITTLUNG>")
    content += make_line(" <INFO_DATEN>")
    content += make_line("  <ART_IDENTIFIKATIONSBEGRIFF>FASTNR</ART_IDENTIFIKATIONSBEGRIFF>")
    fastnr = frappe.get_value("ERPNextAustria Settings", "ERPNextAustria Settings", "fastnr").replace(".", "")
    companies = frappe.get_all("Company", fields=['name'])
    company = companies[0]['name']
    content += make_line("  <IDENTIFIKATIONSBEGRIFF>{0}</IDENTIFIKATIONSBEGRIFF>".format(fastnr))
    content += make_line("  <PAKET_NR>1</PAKET_NR>")
    now = datetime.now()
    content += make_line("  <DATUM_ERSTELLUNG type=\"datum\">{0:04d}-{1:02d}-{2:02d}</DATUM_ERSTELLUNG>".format(now.year, now.month, now.day))
    content += make_line("  <UHRZEIT_ERSTELLUNG type=\"uhrzeit\">{0:02d}:{1:02d}:{2:02d}</UHRZEIT_ERSTELLUNG>".format(now.hour, now.minute, now.second))
    content += make_line("  <ANZAHL_ERKLAERUNGEN>1</ANZAHL_ERKLAERUNGEN>")
    content += make_line(" </INFO_DATEN>")
    content += make_line(" <ERKLAERUNG art=\"U13\">")
    content += make_line("  <SATZNR>1</SATZNR>")
    content += make_line("  <ALLGEMEINE_DATEN>")
    content += make_line("   <ANBRINGEN>U13</ANBRINGEN>")
    content += make_line("   <ZRVON type=\"jahrmonat\">{0:04d}-{1:02d}</ZRVON>".format(int(year), int(month)))
    content += make_line("   <ZRBIS type=\"jahrmonat\">{0:04d}-{1:02d}</ZRBIS>".format(int(year), int(month)))
    content += make_line("   <FASTNR>{0}</FASTNR>".format(fastnr))
    content += make_line("   <KUNDENINFO>{0}</KUNDENINFO>".format(company))
    content += make_line("  </ALLGEMEINE_DATEN>")
    for i in range(0, len(data)):
        content += make_line("  <ZM>")
        content += make_line("   <UID_MS>{0}</UID_MS>".format(data[i][1]))
        content += make_line("   <SUM_BGL type=\"kz\">{0:00d}</SUM_BGL>".format(int(data[i][2])))
        if "{0}".format(data[i][3]) != "":
            content += make_line("   <SOLEI>{0}</SOLEI>".format(data[i][3]))
        content += make_line("  </ZM>")
    content += make_line(" </ERKLAERUNG>")
    content += make_line("</ERKLAERUNGS_UEBERMITTLUNG>")
 
    return { 'content': content }

# adds Windows-compatible line endings (to make the xml look nice)    
def make_line(line):
    return line + "\r\n"
