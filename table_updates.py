"""Incremental flat Treeview updates; unchanged rows retain selection and focus."""
import json


def row_id(key):
    return 'row:'+json.dumps(key,ensure_ascii=True,separators=(',',':'))


def sync_rows(tree,rows):
    """Rows are (unique logical key, display values), in desired display order."""
    desired=[(row_id(key),tuple(values)) for key,values in rows]
    ids=[iid for iid,_ in desired]
    wanted=set(ids)
    if len(wanted)!=len(ids):
        raise ValueError('Duplicate table row key')
    existing=list(tree.get_children())
    existing_set=set(existing)
    removed=[iid for iid in existing if iid not in wanted]
    if removed:
        tree.delete(*removed)
        existing=[iid for iid in existing if iid in wanted]
        existing_set.difference_update(removed)
    for iid,values in desired:
        if iid not in existing_set:
            tree.insert('','end',iid=iid,values=values)
            existing.append(iid)
        elif tuple(map(str,tree.item(iid,'values')))!=tuple(map(str,values)):
            tree.item(iid,values=values)
    if existing!=ids:
        for index,iid in enumerate(ids):
            if existing[index]!=iid:
                tree.move(iid,'',index)
                existing.remove(iid)
                existing.insert(index,iid)
    return ids
