"""Restoration is permitted only with no loaded or pending session."""

def restoration_blocker(app):
    if getattr(app,'running',False) or getattr(app,'pending',False):
        return 'Stop tracking and wait for buffered OCR to finish.'
    if getattr(app,'session_id',None):
        return 'Restart the tracker before restoring history, without opening a session.'
    for flag in ('closing','selecting','update_busy','calibration_busy','restore_busy'):
        if getattr(app,flag,False):
            return 'Wait for the current operation to finish.'
    lock=getattr(app,'archive_backup_lock',None)
    if lock is not None and lock.locked():
        return 'Wait for the current backup operation to finish.'
    if not getattr(app,'archive',None):
        return 'Session archive is unavailable.'
    return None
