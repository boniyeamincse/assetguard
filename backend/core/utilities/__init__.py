"""Small helpers with no dependency on any app."""

from .codes import next_yearly_code
from .requests import client_address

__all__ = ['client_address', 'next_yearly_code']
